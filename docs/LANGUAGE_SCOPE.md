# Language scope

The transcriptor is a family of maps, not a 26-letter cipher. This note defines the family, says which member the accelerator card can run, and then builds the Boolean operations the family needs from truth tables up. Spellings are taken from the language definitions linked below. The card itself is [docs/CORE_CIRCUIT.md](CORE_CIRCUIT.md). Nothing here is an implementation.

A 26-symbol Caesar table is one point in the family: input alphabet of size 26, output alphabet of size 26, regular level. It is a useful check. It is not the width of the machine.

## The family

```
T(Σ_in, Σ_out, level)
```

- `Σ_in` and `Σ_out` are any finite alphabets. Size 2 (bits), size 16 (a hex digit), size 256 (a byte), and size 26 (a letter) are the same kind of parameter. A wide code such as a Unicode scalar is allowed as a mathematical alphabet. On the card it is decoded to a column index first, because a dense table has one column per symbol. The decoder is specified with the instance. It is not an extra Chomsky level.
- `level` is one of `regular`, `context-free`, `context-sensitive`, `recursively-enumerable`.

| level | machine | what is added to the regular core | where it runs |
| --- | --- | --- | --- |
| regular | Finite-state transducer, Mealy when one output symbol is written on the step | Nothing | The accelerator card |
| context-free | Pushdown transducer | A stack unit | Card plus stack, or the host if the stack is not fitted |
| context-sensitive | Linear-bounded automaton with output | A tape whose length is bounded by a constant times the input length | Host, unless a later design adds that tape |
| recursively enumerable | Turing machine. Diophantine definitions sit here by the MRDP theorem | Unbounded tape, or an unbounded search for integer witnesses | The general-purpose host |

The hardware core covers only the regular level. Each step up adds memory the finite state register does not have: a stack, then a linear tape, then an unbounded tape. The hierarchy and the closure facts are written out in [the Chomsky note](https://github.com/arccoxx/transcriptor/blob/cursor/transcriptor-concept-docs-9024/docs/CHOMSKY.md). The MRDP identification of Diophantine sets with recursively enumerable sets is in [the prior-art note](https://github.com/arccoxx/transcriptor/blob/cursor/transcriptor-concept-docs-9024/docs/PRIOR_ART.md).

An instance names its alphabets, its level, and, for every level above regular, the memory unit. An instance that omits the level is not yet a map.

## Boolean operations from the truth tables

The bits below are the symbols of a two-letter alphabet. They are also the values a finite-state map can emit. The sixteen binary Boolean functions, and the one unary function NOT, are the whole propositional fragment. No language in the comparison table has more propositional connectives than these.

NOT:

| x | NOT x |
| --- | --- |
| 0 | 1 |
| 1 | 0 |

AND, OR, XOR, IMPLIES (`x → y`), and IFF (`x ↔ y`):

| x | y | AND | OR | XOR | IMPLIES | IFF |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 0 | 0 | 0 | 0 | 1 | 1 |
| 0 | 1 | 0 | 1 | 1 | 1 | 0 |
| 1 | 0 | 0 | 1 | 1 | 0 | 0 |
| 1 | 1 | 1 | 1 | 0 | 1 | 1 |

NAND is NOT AND. NOR is NOT OR. Each of NAND and NOR is functionally complete: every truth table above is a circuit of that one gate. The set {NOT, AND} is complete as well, because NAND is NOT applied to AND, and NAND is complete. {NOT, OR} is complete for the dual reason.

The derivations used below, in the order the primitives are introduced, are:

```
OR(x, y)      = NOT (AND (NOT x, NOT y))
XOR(x, y)     = OR (AND (x, NOT y), AND (NOT x, y))
IMPLIES(x, y) = OR (NOT x, y)
IFF(x, y)     = AND (IMPLIES(x, y), IMPLIES(y, x))
```

Those four equations are identities of the tables. They are not new primitives.

## Quantifiers are folds, and only over a finite stream

On a finite list of bits `b1 … bn`:

```
ALL = AND(b1, AND(b2, … ))     start from 1, so the empty list is 1
ANY = OR (b1, OR (b2, … ))     start from 0, so the empty list is 0
```

The empty cases match the identities of AND and OR. They also match the documented empty cases of `all` and `any` in Python and in q, cited below.

A fold of AND needs two states, `acc-true` and `acc-false`. Start at `acc-true`. Input 0 moves to `acc-false` and stays there. Input 1 stays. The state at the end of the stream is the answer. A fold of OR is the dual, started at `acc-false`. The machine does not store the length. The length is the stream.

```
state = 1
for bit in stream:
    state = AND(state, bit)
emit state
```

That loop is a regular map from the bit alphabet to a single bit. It is the quantifier fragment the card can run.

The fold is finite-state only when each `bit` is already a symbol the fabric can see, produced by a regular predicate. Three cases leave the card:

- The domain is infinite. The stream never ends, and a 2-state machine that has not been told to stop has not answered.
- The predicate that produces each bit needs a stack or a tape. The product of that predicate with the accumulator is no longer a finite-state map.
- The quantifier is a search with bindings and backtracking, as in Prolog, and the search has not been compiled into a finite bit stream.

"For all" over a finite domain of a regular predicate is a fold. "For all" as a general logical quantifier is not a gate.

## How the same operations are spelled

Short-circuit means the language may skip the second operand when the first already decides the value. A bitwise operator combines bits inside an integer and always reads both operands. Array languages in this table do not short-circuit: the array is the argument.

### C

The C11 draft N1570 is the public text used here: [n1570.html](https://port70.net/~nsz/c/c11/n1570.html). Logical negation `!` and bitwise complement `~` are unary operators in 6.5.3.3. Bitwise AND `&`, exclusive OR `^`, and inclusive OR `|` are 6.5.10–6.5.12. Logical AND `&&` and logical OR `||` are 6.5.13–6.5.14. The logical pair are sequenced left to right, and the second operand is not evaluated when the first already determines the result. The bitwise trio always evaluate both operands.

C has no implication operator, no biconditional operator, and no `all` or `any`. On the values 0 and 1, `!x || y` matches IMPLIES and `x == y` matches IFF. `==` on general integers is equality, not a Boolean connective. There is no quantifier form. A programmer writes a loop. That loop is the 2-state fold if the body is a Boolean, and it is ordinary host code otherwise.

### Python

Boolean operations and bitwise operations are in the language reference: [expressions](https://docs.python.org/3/reference/expressions.html). `not`, `and`, and `or` short-circuit. `and` and `or` return the deciding operand, which is not always a `bool`. Bitwise `|`, `^`, `&`, and unary `~` do not short-circuit. `all` and `any` are in the library reference: [functions](https://docs.python.org/3/library/functions.html). They short-circuit. `all` of an empty iterable is true. `any` of an empty iterable is false. There is no implication operator. `==` is equality.

### Haskell

The Haskell 2010 report defines the Boolean type and the operators in the expression chapter: [chapter 3](https://www.haskell.org/onlinereport/haskell2010/haskellch3.html). The concrete Prelude used by current GHC documents `not`, `&&`, `||`, `and`, `or`, `all`, and `any`: [Prelude](https://hackage.haskell.org/package/base/docs/Prelude.html). `&&` and `||` are lazy, which is the short-circuit. `and` and `or` are folds; the report of their behavior on infinite structures is the same absorbing-state fact as the 2-state machine (a `False` finitely far from the left end decides `and`). Bitwise operations are a different class, `Data.Bits`, with `xor` and `complement` among the methods: [Data.Bits](https://hackage.haskell.org/package/base/docs/Data-Bits.html). On `Bool`, `==` is IFF and `/=` is XOR. The keyword `forall` is a type quantifier in the extensions that enable it. It is not a value-level fold.

### APL

Dyalog's language reference is the source. The primitive-function index lists the glyphs: [Primitive Functions](https://docs.dyalog.com/21.0/language-reference-guide/primitive-functions/). The same assignments are in the [Language Reference Guide (PDF)](https://docs.dyalog.com/20.0/files/Dyalog_APL_Language_Reference_Guide.pdf).

| glyph | monadic | dyadic on Booleans |
| --- | --- | --- |
| `~` | NOT | Without (set difference), not a connective |
| `∧` |  | AND. On other numbers this glyph is lowest common multiple |
| `∨` |  | OR. On other numbers this glyph is greatest common divisor |
| `⍲` |  | NAND. [Page](https://docs.dyalog.com/21.0/language-reference-guide/primitive-functions/nand/) |
| `⍱` |  | NOR. [Page](https://docs.dyalog.com/21.0/language-reference-guide/primitive-functions/nor/) |
| `=` |  | Equal, which is IFF on Booleans. [Page](https://docs.dyalog.com/21.0/language-reference-guide/primitive-functions/equal-to/) |
| `≠` | Unique mask | Not equal, which is XOR on Booleans. [Page](https://docs.dyalog.com/21.0/language-reference-guide/primitive-functions/not-equal-to/) |
| `~` | [NOT](https://docs.dyalog.com/21.0/language-reference-guide/primitive-functions/not/) |  |

There is no short-circuit: these are scalar functions of the whole array. There is no separate bitwise layer. `∧` on integers is not "AND of the bits"; it is LCM. Reduction is the quantifier form: [Reduce](https://docs.dyalog.com/21.0/language-reference-guide/primitive-operators/reduce/) gives `∧/` and `∨/`. Less-than-or-equal `≤` coincides with IMPLIES on the two Booleans. It is the comparison primitive, documented as Less Than Or Equal To, not an implication keyword.

### J

The J dictionary is the source. Each verb below is the dyadic (or, for NOT, the monadic) Boolean case. Several of these glyphs also have a numeric meaning, as in APL.

| spelling | dictionary | Boolean reading |
| --- | --- | --- |
| `-. y` | [Not](https://www.jsoftware.com/help/dictionary/d121.htm) | NOT. Dyadic `-.` is Less, a set difference, not a connective |
| `x *. y` | [LCM (And)](https://www.jsoftware.com/help/dictionary/d111.htm) | AND |
| `x +. y` | [GCD (Or)](https://www.jsoftware.com/help/dictionary/d101.htm) | OR |
| `x *: y` | [Not-And](https://www.jsoftware.com/help/dictionary/d112.htm) | NAND. Monadic `*:` is Square |
| `x +: y` | [Not-Or](https://www.jsoftware.com/help/dictionary/d102.htm) | NOR |
| `x = y` | [Equal](https://www.jsoftware.com/help/dictionary/d000.htm) | IFF on Booleans |
| `x ~: y` | [Not-Equal](https://www.jsoftware.com/help/dictionary/d222.htm) | XOR on Booleans |

No short-circuit. The fold is Insert, [/](https://www.jsoftware.com/help/dictionary/d420.htm): `*./` is ALL and `+./` is ANY. There is no implication primitive. On Booleans, less-or-equal coincides with IMPLIES, and it remains a comparison.

### q and K

The kdb+ q reference is the manual for this family.

| spelling | page | meaning |
| --- | --- | --- |
| `not x` | [not](https://code.kx.com/q/ref/not/) | Not zero. `not 0` is `1b`. `not 2` is `0b`. It is not restricted to a Boolean operand |
| `x and y`, `x & y` | [and](https://code.kx.com/q/ref/and/) | Lesser of the two values. On Booleans, AND |
| `x or y`, `x \| y` | [or](https://code.kx.com/q/ref/or/) | Greater of the two values. On Booleans, OR |
| `x <> y` | [not equal](https://code.kx.com/q/ref/not-equal/) | Not equal. On Booleans, XOR. There is no `xor` page in the reference |
| `x = y` | [equal](https://code.kx.com/q/ref/equal/) | Equal. On Booleans, IFF |
| `x ~ y` | [match](https://code.kx.com/q/ref/match/) | Match. This is not NOT |
| `all x`, `any x` | [all, any](https://code.kx.com/q/ref/all-any/) | Folds. `all` of an empty list is `1b`. `any` of an empty list is `0b` |

No short-circuit: these are atomic or aggregate functions of the whole argument. The glyphs `&` and `|` are the K-style spellings of the same two q primitives. This note does not assign a separate K glyph to NOT. In q the keyword is `not`, and `~` is match.

### Prolog

SWI-Prolog's manual is the source for the spellings, and it marks what is ISO control versus a SWI predicate.

| spelling | page | what it actually is |
| --- | --- | --- |
| `\+ Goal` | [negation as failure](https://www.swi-prolog.org/pldoc/doc_for?object=%5C%2B/1) | Succeeds when `Goal` has no proof. It is not the truth table for NOT |
| `,` | [control](https://www.swi-prolog.org/pldoc/man?section=control) and [operators](https://www.swi-prolog.org/pldoc/man?section=operators) | Conjunction. If the first goal fails, the second is not tried |
| `;` | same | Disjunction |
| `->` | same | If-then. It commits. It is not material implication |
| `forall(Cond, Action)` | [forall/2](https://www.swi-prolog.org/pldoc/man?predicate=forall%2F2) | SWI defines it as `\+ (Cond, \+ Action)`. It does not bind variables. It is not an ISO core predicate |

Prolog has no bitwise Boolean type in these operators, no XOR primitive, and no IFF primitive. A finite ground generator compiled to a stream of success and failure bits can be fed to the 2-state fold. An open search cannot.

### Side-by-side

|  | NOT | AND | OR | XOR | IFF | quantifier form | short-circuit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C | `!` (bitwise `~`) | `&&` (bitwise `&`) | `\|\|` (bitwise `\|`) | bitwise `^` only | `==` on 0 and 1 | a loop | `&&` `\|\|` only |
| Python | `not` | `and` | `or` | bitwise `^` | `==` | `all` `any` | `and` `or` `all` `any` |
| Haskell | `not` | `&&` | `\|\|` | `/=` on `Bool`; `xor` in `Data.Bits` | `==` | `all` `any` `and` `or` | `&&` `\|\|` and the folds, by laziness |
| APL | `~` | `∧` | `∨` | `≠` | `=` | `∧/` `∨/` | no |
| J | `-.` | `*.` | `+.` | `~:` | `=` | `*./` `+./` | no |
| q | `not` | `and` / `&` | `or` / `\|` | `<>` | `=` | `all` `any` | no |
| Prolog | `\+` as failure | `,` | `;` | none | none | SWI `forall/2` | failure skips the rest of a conjunction |

## Onto the finite-state substrate

| language construct | circuit |
| --- | --- |
| Bitwise `~ & \| ^` on a word that is already in registers | One gate per bit lane. No state register. One combinational step. The lanes are independent one-state maps |
| `not` / `~` / `!` / `-.` on a single bit | The NOT gate. One state is enough, because there is no memory |
| `and` / `or` when both bits are present | The AND or OR gate. Same cycle. No fold |
| Short-circuit `&&` `\|\|` `and` `or` | The 2-state absorbing machine if the operands arrive as a stream. Skipping a side effect is a host rule: do not launch the second computation. The gate has no side effect to skip |
| `all` / `any` / `∧/` / `*./` / `all` in q | The 2-state accumulator above, one bit of state per symbol of a finite stream |
| Implication and IFF | The derived gates. They do not need their own state |
| Prolog `\+` and `forall/2` | Host search. Only the finite ground residue, already reduced to bits, is the fold |
| A predicate that itself needs a stack | Not the product of a regular map with the accumulator. The stack unit, or the host |

The card's transition SRAM stores these gates as tables when someone wants them in the same image as a lexer. A one-state table with two columns is a gate. A two-state table is the quantifier fold. That is the whole propositional and finite-quantifier fragment.

## A minimal language, in the spirit of J and q

Call the sketch **L0**. It is a finite verb table plus one adverb, written so that every Boolean function is a composition. It is not a program, not a parser, and not a claim that J or q is missing anything. J and q already contain these functions. L0 keeps only the generators, in the order they are derived, which is the point of a small primitive table: finite symbols, unbounded compositions of those symbols.

Nouns are arrays of bits, including the empty array. A verb is written `x v y` when dyadic and `v y` when monadic, as in J and q.

### Primitives

| spelling | arity | definition |
| --- | --- | --- |
| `~` | monadic | NOT |
| `&` | dyadic | AND |

Nothing else is primitive.

### Derived verbs, in order

```
x | y   =  ~ ((~ x) & (~ y))              OR
x ^ y   =  (x & ~ y) | (~ x & y)          XOR
x -> y  =  (~ x) | y                      IMPLIES
x = y   =  (x -> y) & (y -> x)            IFF
```

Each right-hand side uses only earlier lines and the two primitives. NAND is `~ (x & y)`. NOR is `(~ x) & (~ y)`. Both fall out before OR is even named, which is a check on the primitive set: {NOT, AND} was already complete.

### The sixteen binary functions

Columns of the result are `f(0,0) f(0,1) f(1,0) f(1,1)`. Each term uses only `~` and `&`, which is the reachability claim written out.

| bits | name | a term |
| --- | --- | --- |
| 0000 | constant 0 | `x & ~ x` |
| 0001 | AND | `x & y` |
| 0010 | and-not | `x & ~ y` |
| 0011 | left | `x & ~ (y & ~ y)` |
| 0100 | not-and | `~ x & y` |
| 0101 | right | `y & ~ (x & ~ x)` |
| 0110 | XOR | `~ (~ (x & ~ y) & ~ (~ x & y))` |
| 0111 | OR | `~ (~ x & ~ y)` |
| 1000 | NOR | `~ x & ~ y` |
| 1001 | IFF | `~ (~ (x & y) & ~ (~ x & ~ y))` |
| 1010 | not right | `~ y` |
| 1011 | implied by | `~ (y & ~ x)` |
| 1100 | not left | `~ x` |
| 1101 | IMPLIES | `~ (x & ~ y)` |
| 1110 | NAND | `~ (x & y)` |
| 1111 | constant 1 | `~ (x & ~ x)` |

### One adverb, then the quantifiers

`/` is the only adverb. `v/` folds a dyadic verb from the left. The start value is the identity of that verb: `1` for `&`, `0` for `|`.

```
&/ bits   =  ALL
|/ bits   =  ANY
```

`|/` is legal only after `|` has been derived. The adverb does not add a Boolean function of two bits. It adds the 2-state machine. On the card, `&/` is the parity-style table with a different transition: state bit `s`, input bit `b`, next state `s & b`, and the output is emitted when the stream ends.

### Composition rules

1. The primitive table is exactly `~` and `&`.
2. A line may name a verb only from primitives and earlier lines.
3. Juxtaposition composes: `(f g) y` means `f (g y)`. Dyadic verbs still take their left and right arguments.
4. `/` applies to one dyadic verb. In this sketch that verb is `&` or the derived `|`.
5. There is no primitive for OR, XOR, implication, agreement, or a quantifier. Each of those words is a composition. Adding a glyph for one of them is an abbreviation, not an extension of what can be computed.

That is the sense of "finite symbol table, infinite compositions." Sixteen binary tables, both folds, and every formula built by stacking them, all sit in the regular level of `T`. A formula whose bound variable ranges over an infinite domain, or whose matrix is a context-free predicate, is a different `level` argument. It is not an L0 verb.

## Update 2026-12-08: runnable family

`family.T(Σ_in, Σ_out, level)` builds the machine. `alphabet_of_size` covers k = 1, 2, 26, and 256. A three-symbol Unicode alphabet (`A`, U+1F600, U+10000) is a decoder onto three columns, not a column per scalar. Regular is the Mealy table. Context-free is the one-stack pushdown transducer, and CYK when `productions` is set. Context-sensitive is a noncontracting grammar or a linear-bounded automaton with an explicit length factor. Recursively enumerable, including the name `DIOPHANTINE`, is a Turing machine with a step budget: exhausting the budget returns `unknown` and does not reject. CYK is O(n^3 |G|). Context-sensitive membership is decidable here and PSPACE-complete in general. Recursively enumerable membership is undecidable. None of those three is claimed optimal. The regular-tier claims are in `docs/OPTIMALITY.md`.
