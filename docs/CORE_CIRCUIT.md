# Core circuit

A design note for a transcriptor accelerator card. No silicon and no program are specified here. The card is a finite-state fabric for the regular layer of the Chomsky hierarchy: it reads one symbol, looks up one transition, writes the output symbols, and updates a state register. That is a Mealy machine laid out as memory.

This note does not claim that layout as a new invention. Hardware NFA fabrics, FPGA regex engines, and finite-state transducers already exist. They are cited in [docs/RELATED_HARDWARE.md](RELATED_HARDWARE.md). The companion description of the transcriptor as a symbol-to-symbol circuit is [the concept note](https://github.com/arccoxx/transcriptor/blob/cursor/transcriptor-concept-docs-9024/docs/ARCHITECTURE.md) and [the Chomsky note](https://github.com/arccoxx/transcriptor/blob/cursor/transcriptor-concept-docs-9024/docs/CHOMSKY.md) on the documentation branch. This file is the hardware reading of the regular tier only.

The alphabet is a parameter. A 26-letter cipher is one table, not the shape of the card. Any finite input alphabet and any finite output alphabet are allowed. How large alphabets meet a dense memory is covered with the size formula below.

## What the card accelerates

The datapath is useful when the next output depends on a finite summary of the symbols already seen, and one symbol is enough to update that summary.

- Tokenizing and lexing a regular token grammar: identifiers, numbers, whitespace, operators.
- Regular-expression and pattern matching, once the pattern has been compiled to a deterministic table or to a bit-parallel NFA that fits the fabric.
- Cipher and encoding transcoding when the map is a Mealy machine: substitution, a periodic key, a fixed-size block conversion.
- Protocol parsing for the regular fragment: magic numbers, fixed headers, delimited fields with a finite set of modes. A length field that only selects among a finite menu of modes still fits. A length that opens an unbounded nested payload does not.
- Composition of two such maps, either as two pipeline stages or as one product table. Both are described below.

On a hit in on-card memory, the step is one memory read. The time per symbol does not grow with the position in the stream. It grows only if the table is not resident, or if the active NFA does not fit the fabric width. Those cases are stated with the tradeoffs, not hidden in the constant.

## What the card cannot do

A finite state register cannot remember an unbounded count, and it cannot match brackets at unbounded depth. Those jobs need a stack or a tape. They are outside this card.

- Context-free structure: nested parentheses, nested length prefixes, a derivation that must be rebracketed. A pushdown transducer is the regular core plus a stack unit. The stack is not on this card. [docs/LANGUAGE_SCOPE.md](LANGUAGE_SCOPE.md) places it.
- Counting past a fixed bound. A counter with a maximum of `k` is `k + 1` states and is still regular. An unbounded counter is not.
- Context-sensitive rewriting that needs a tape linear in the input, and arbitrary computation, including an unrestricted Diophantine search. Those run on the host.
- Anything whose specification is not a function of a finite state. If two transitions in the loaded table disagree, the card traps. It does not pick a row.

PCRE backreferences, lookaround that refers to an unbounded captured string, and a Prolog search are host work. The Micron Automata Processor, the closest published chip, drew the same line for backreferences: the NFA runs in hardware, and those constructs are finished in software. See the related-hardware note.

## Beside a general-purpose core

The card is an accelerator beside a host CPU, not a replacement for one. The host is the general-purpose core. It compiles tables, decides which streams are regular, and runs everything the card traps.

| path | who | what moves |
| --- | --- | --- |
| Table load | Host writes, card stores | Transition cells into on-card SRAM, over the host bus |
| Stream | DMA both ways | Input symbols in, output symbols out, without a per-symbol interrupt |
| Step | Card | One lookup, one state update, one output beat |
| Trap | Card signals, host resumes | A reserved cell means "not this table." The card stops at that offset and raises an interrupt |
| Non-regular job | Host | Stack, tape, or a program. The card does not pretend to finish it |

The host bus is whatever the platform already uses to reach a peripheral. This note does not pick PCIe, AXI, or a memory-mapped window. It requires three operations: write the table, stream symbols, and receive a trap with the stream offset and the state. A trap is the hardware form of the abstention `unknown` in the concept note. The stream up to the trap is valid. The symbol that trapped is not consumed by a guess.

DMA is for throughput. A single-symbol programmed I/O port is enough for a bring-up. The constant-time claim is about the on-card step, not about the bus.

## Block diagram

```
                         host bus
                            |
              +-------------+-------------+
              |                           |
              v                           v
       +--------------+           +---------------+
       | table loader |           | DMA / stream  |
       | (write SRAM) |           | control       |
       +------+-------+           +-------+-------+
              |                           |
              | cells                     | input symbols
              v                           v
   input symbol stream
              |
              v
       +----------------+
       | symbol decoder |  code point or byte -> column index
       +-------+--------+
               |
               |  column x
               v
       +----------------------------------+
       | transition SRAM / LUT            |
       | address = q * |Sigma| + x        |
       | cell = next state , output field |
       +--------+-------------------------+
                |
                | next q              output field
                v                           |
       +------------------+                 v
       | state register q |          +--------------+
       | (feeds address)  |<---------| output       |
       +------------------+          | encoder      |
                                     +------+-------+
                                            |
                                            v
                                   output symbol stream
                                            |
                                            +--> trap code --> host interrupt
```

The state register is part of the address. The decoder is part of the column. The loader is not on the symbol path. The trap wire is how a non-regular tail leaves the card.

## Transition table

Rows are states. Columns are input symbols after decoding. Each cell holds the next state and the output field.

```
cell(q, x) = (q', output field)
```

One step, for a letter-to-letter Mealy table:

```
(q', y) = cell(q, x)
emit y
q = q'
```

A two-state parity map, input alphabet `{0, 1}`, output alphabet `{0, 1}`, shows the shape without borrowing a 26-letter cipher. `E` is even parity so far, `O` is odd. The output is the parity after the new bit.

| state | input 0 | input 1 |
| --- | --- | --- |
| E | E, emit 0 | O, emit 1 |
| O | O, emit 1 | E, emit 0 |

Start at `E`. The stream `1 1 0` visits `O`, `E`, `E` and emits `1 0 0`.

### Memory

Let `|Q|` be the number of states and `|Σ|` the number of columns. The next-state field is `ceil(log2 |Q|)` bits. The output field is `output bits`, defined by the output format:

- One output symbol from `Σ_out`: `ceil(log2 |Σ_out|)` bits.
- At most `k` output symbols, including the empty output: `ceil(log2 (k + 1))` length bits plus `k * ceil(log2 |Σ_out|)` bits, or a pointer into a separate output-string table of a fixed width.
- A trap is one reserved next-state code, stolen from the state field or stored as a flag bit. If it is stolen, `|Q|` in the formula includes it.

The user's dense-table size is the bit count

```
|Q| × |Σ| × (ceil(log2 |Q|) + output bits)
```

The parity table is `|Q| = 2`, `|Σ| = 2`, one output bit: `2 × 2 × (1 + 1) = 8` bits.

A one-state Caesar table on 26 letters is a legal instance of the same formula: `|Q| = 1`, `|Σ| = 26`, output bits `ceil(log2 26) = 5`, total `26 × 5` bits. It is not a privileged size. A byte alphabet is `|Σ| = 256`. A dense table over raw Unicode code points is a legal formula and a bad layout: the symbol decoder should first map the wide code onto a small column alphabet (byte classes, token classes). That map is itself a one-state finite function, still regular, and it is what keeps the SRAM index small. The Automata Processor made the same cut in practice: an 8-bit symbol, decoded to one of 256 rows. See the related-hardware note.

If the table does not fit in on-card SRAM, the constant-time claim applies only to the resident portion. Paging a table from host memory is a miss path, not a symbol step.

## DFA table versus NFA fabric

| | Deterministic Mealy / DFA table | Bit-parallel NFA | State-element fabric (Automata Processor style) |
| --- | --- | --- | --- |
| State per step | Exactly one register | A bit vector of active states | A set of active state elements |
| Work per symbol | One SRAM read | AND/OR across the vector | Broadcast the symbol; each element decides locally |
| Time | One cycle if the cell is on card | One cycle if the vector width fits the fabric, otherwise `ceil(\|Q\| / W)` cycles | One cycle for the elements on the chip |
| Memory shape | Dense `\|Q\| × \|Σ\|` cells | A Boolean matrix, or per-state symbol class plus successors | Per-element symbol class and a routing matrix, not a dense product |
| When it wins | The minimized DFA is small | The pattern is an NFA with few states and a large deterministic blow-up | Many patterns run on the same symbol at once |
| When it loses | A short regex can have an exponential DFA | A dense `\|Q\| × \|Q\|` matrix is large | Routing and the element count are the limit, not a formula in this note |

The block diagram is the deterministic table. An NFA fabric is an alternate use of the same card only if the SRAM is re-read as masks and the state register is widened into a vector. That is a mode, not a second theory of what "regular" means. Both modes recognize regular languages. Neither mode grows a stack.

## Minimization

The host minimizes before it loads.

- A deterministic automaton has a canonical minimum state set. Hopcroft's algorithm is the usual construction; a survey of the bounds and the partition refinement is [DFA minimization](https://en.wikipedia.org/wiki/DFA_minimization). The card stores the result. It does not run the algorithm.
- A letter-to-letter Mealy machine minimizes by the same idea, splitting states that disagree on the next state or on the output symbol. The parity table above is already minimal.
- An arbitrary NFA has no cheap canonical minimum, and equivalence of general rational relations is undecidable. The host may determinize, or it may load a bit-parallel NFA as written. This note does not promise an on-card minimizer.

Loading an unminimized table is correct and merely larger. Loading two cells that disagree for the same `(q, x)` is a conflict. The loader should reject it. If it is loaded anyway, the step traps.

## Composition in hardware

Two Mealy maps compose. The hardware has two placements.

**Pipeline.** The output register of the first table is the input of the second. Each table keeps its own state register. Memory is the sum of the two tables. After a one-cycle fill, a letter-to-letter pair still accepts one input symbol per cycle. The intermediate symbol is a wire, not a host buffer. This is the right layout when both tables already fit and the intermediate alphabet of the first map is the input alphabet of the second.

**Product table.** The host, or a later loader, builds one table whose state is a pair `(q1, q2)`:

```
z, q1' = cell1(q1, x)
y, q2' = cell2(q2, z)
cell((q1, q2), x) = ((q1', q2'), y)
```

Memory follows the same formula with `|Q| = |Q1| × |Q2|`. The symbol step is again one read. The product is what you want when the pipeline's intermediate traffic is the problem, or when the composed map should be shipped as one image. It is what you do not want when the product of the state sets no longer fits and the separate tables do.

If the first map may emit several symbols, the second stage drains them through a small output FIFO. Throughput stays one input symbol per cycle only while that FIFO bound holds. An unbounded intermediate string is a sign the map was not letter-to-letter and needs an explicit bound before it is called constant-time.

Composition of a regular map with a stack machine is not this construction. The product of two stacks is not a stack. That limit is why the pushdown tier is outside the card and is not pipelined blindly. The Chomsky note on the documentation branch records the same closure fact for the mathematical objects.

## What a later implementation would have to show

Still not built here.

1. The parity table above, and one transcoding table whose alphabet is not 26 letters, both loaded as cells and stepped by the pseudocode.
2. A trap on a symbol outside the decoder's columns, with the offset reported and no invented output.
3. A pipeline of two letter-to-letter tables whose paired run matches the product table on the same stream.
4. A nested-bracket input that traps, rather than a silent wrong parse.

## Update 2026-12-08: the program

The list above is implemented in `src/transcriptor`. `dense.py` is the reference interpreter: a Python list, one cell read per in-alphabet symbol, trace `(state, symbol, next, output)`, trap offset, and SHA-256 of the canonical `TTR1` bytes. `fast.py` is the same function in flat `array.array('i')` buffers addressed by `state * k + symbol`. `batch_codes` is the NumPy path: one gather per time step, no Python strings in that loop. Serial `array.array` indexing still boxes integers; that overhead is measured separately from the gather in `BENCHMARKS.md` and is not claimed to be faster than the reference list. The NRL spelling map is a pipeline of two flat tables (right-to-left annotation, then left-to-right rule choice), two lookups per character, because the product alphabet was not the table that was built. Nested brackets past a fixed depth trap. The parity table and a 256-symbol rotation are both in the tests.
