# Architecture

This is a proposal for how the transcriptor could be built later. There is no code in this repository. There is no data file of transitions yet. The other repository, [arccoxx/pure-symbolic-lm](https://github.com/arccoxx/pure-symbolic-lm), is not modified by this proposal and is not a dependency of it.

The placement of the three tiers is argued in [docs/CHOMSKY.md](CHOMSKY.md). The prior art those tiers rest on is [docs/PRIOR_ART.md](PRIOR_ART.md). The compression question is [docs/KOLMOGOROV.md](KOLMOGOROV.md).

## What the circuit is

A named map from one finite alphabet to another.

- The alphabet is an explicit list of symbols, versioned with the map.
- A step reads a symbol, consults a finite state, writes zero or more output symbols, and enters the next state. Zero outputs are allowed so a fixed-size buffer can fill. The buffer bound is part of the map's description.
- Every step that writes a symbol records the transition id that wrote it.
- A symbol outside the alphabet, a missing transition, or two transitions that disagree on the output produce a failure. The failure value is the string `unknown`. The trace records which condition failed. The circuit does not substitute a nearby symbol.

That is a Mealy machine when every step writes one symbol, and a sequential transducer when the output is delayed by a fixed bound. Both are the regular core. The Caesar map `KHOOR → IFMMP` is the acceptance example: 26 transitions, one state, shift −2. The hex map `4B → 5C` is the second acceptance example. Their definitions are in the [README](../README.md). A later table that disagrees with those two examples is wrong.

Composition is a derived map, not a second semantics. The composite of the +3 Caesar encipherment's inverse with the +1 encipherment is the −2 map. Checking that identity by hand is a gate for any future implementation: `(+3 ciphertext) then (shift −2)` equals `(+1 ciphertext)` on `HELLO`, and on at least one string that wraps the alphabet (`Y` at +3 is `B`; `B` at −2 is `Z`; `Y` at +1 is `Z`).

## What it is not

- It is not a cryptosystem. The Caesar direct map is the difference of two keys. Proxy re-encryption is the construction that has a security definition for ciphertext-to-ciphertext transfer. This circuit does not.
- It is not a language model. It does not predict a next token. It applies a map or it abstains.
- It is not a search over polynomials. The Diophantine equation in the README is a comment on the Caesar table until a bound is attached.
- It is not an edit to pure-symbolic-lm. Interoperation below is a pipeline across two repositories, described so a later change can follow it.

## Tiers

### Regular core

The only tier the acceptance examples use.

Maps that belong here: substitution ciphers, Caesar and periodic Vigenère, fixed alphabets relabeled one symbol at a time, and fixed-block radix conversion (hex pairs, base64 groups) whose buffer is a constant.

Maps are data: a list of transitions `(state, input) → (output string, next state)`, plus the start state and the accepting states. Composition of two such tables is another table. Inverse is defined when the relation is a bijection. Caesar shifts are bijections. A map that erases symbols is not, and the proposal does not invent an inverse for it.

Weights are out of scope. Mohri's weighted transducers are the prior art if a later design wants costs. This proposal stays unweighted so that "the transition fired" remains a yes-or-no trace.

### Pushdown tier

Off unless a named encoding has unbounded nesting.

The test for turning it on is local: exhibit a family of inputs whose required memory grows with the nesting depth, and show that any finite-state map fails on a large enough member. Brackets and nested length prefixes are the expected examples. A single extra symbol of look-ahead is not such an example. Look-ahead of a fixed bound stays in the regular core.

If two nested maps must be chained, the variant to specify is the well-nested visibly pushdown transducer, because that is the subclass known to be closed under composition. A general pushdown transducer is the wrong default: functionality and equivalence are undecidable there. Citations are in the Chomsky note.

A pushdown map does not silently wrap a regular map. The document that adds one names the encoding, the stack alphabet, and the regular maps it must not be confused with.

### Diophantine tier

A polynomial with integer coefficients, plus a list of which variables are symbols and which are auxiliaries.

The author's word for this was "Dianefontine." The proposal keeps the reading "Diophantine," and keeps the note that the term may be revised.

Unrestricted, this tier is a universal programming notation, by the MRDP theorem. The proposal treats an unrestricted equation as a remark, not as a step that runs.

A runnable instance carries three bounds, written next to the polynomial: maximum degree, maximum number of variables, and a finite search range for every auxiliary. The Caesar sketch is the pattern:

```text
y - x - 3 - 26k = 0
x, y ∈ {0, …, 25}
k ∈ {-1, 0}
```

Inside those bounds the solutions are exactly the +3 table, and they can be enumerated and compared with the regular map. A bound that is missing means the instance is not executable. Other mapping functions are allowed. Each one has to land in a tier by the same test: finite memory, one stack with a stated nesting discipline, or an explicit bound. A function that is only a prose description does not get a tier.

## Trace

A successful run yields a sequence of steps:

| field | meaning |
| --- | --- |
| `map` | Name and version of the transition table |
| `state` | State before the input symbol |
| `input` | The symbol consumed |
| `output` | The symbols emitted, possibly none |
| `id` | The transition id |
| `next` | State after the step |

A failure yields `output: unknown` and one step whose id says why: `symbol-outside-alphabet`, `no-transition`, or `conflict`. Conflicts are two transitions in the same table that accept the same state and input and disagree on the output. The table is then not a function. The run abstains rather than picking a row.

This shape is deliberate and close to the trace of the symbolic core described below. The fields are not a claim of a shared schema. They are a proposal for this repository.

## Interoperation with pure-symbolic-lm

The public core at commit [`755b9d3`](https://github.com/arccoxx/pure-symbolic-lm/tree/755b9d31702b5d6002cdbe4bc9ba225908145736) (8 December 2026) is a frozen symbolic program. Its [README](https://github.com/arccoxx/pure-symbolic-lm/blob/755b9d31702b5d6002cdbe4bc9ba225908145736/README.md) is the contract: no learned parameters in the core, canonical JSON, a trace that names the rule or edge, and the string `unknown` when nothing fires.

What that repository actually stores, on that commit:

- Input characters become grapheme steps. Each character is a `letter`, a `space`, or a `mark`. The code is [`pslm/core/letters.py`](https://github.com/arccoxx/pure-symbolic-lm/blob/755b9d31702b5d6002cdbe4bc9ba225908145736/pslm/core/letters.py).
- Letter-to-sound is a finite table of NRL rules. Each rule is a regular pattern around a literal span, and the first match wins. The code is [`pslm/core/phonemes.py`](https://github.com/arccoxx/pure-symbolic-lm/blob/755b9d31702b5d6002cdbe4bc9ba225908145736/pslm/core/phonemes.py). Some patterns include a starred consonant or vowel class, so the look-ahead is not a fixed window. The scan is still a deterministic symbolic pass: no stack, no learned weight. It sits in the same family as this project's regular tier. The two tables answer different questions and stay in different repositories.
- A proposition in the ontology is an integer triple `(subject, relation, object)` over an interned string table. The edges live in `data/stack/ontology_edges.tsv`. The strings live in `data/stack/ontology_strings.txt`. The traversal is [`pslm/core/ontology.py`](https://github.com/arccoxx/pure-symbolic-lm/blob/755b9d31702b5d6002cdbe4bc9ba225908145736/pslm/core/ontology.py). On this commit the ontology code can return the status `contradiction` for a recorded conflict. The README's stated miss is `unknown`. Both are abstentions with a trace. This proposal does not add a third abstention word.

There is no separate format in that repository named "bit-string proposition encoding." The integer triple is already a discrete encoding: each id is a bit pattern, written in decimal in the TSV. A packed bit string is a relabeling of that triple, and it belongs to a later spec, not to a claim that the packed form already ships.

The proposed packed form, when someone writes it:

- Three fixed-width unsigned integers, in the order subject, relation, object.
- The width is part of the map version. It has to fit every id in the string table it names.
- The string table is not packed inside the triple. It is a separate alphabet, shared by name and version.
- Conversion from the decimal TSV line to those bytes is a finite transducer with a bounded buffer: read digits, emit bytes, respect the field separator. Variable-length integers with a reserved terminator are still regular. A list of triples is regular if the list is flat and a separator is reserved.
- A nested encoding, triples inside triples at arbitrary depth, is the pushdown tier. It is not the default packing.

The transcriptor does not decide whether an edge is true. It changes representation. Lookup, the `IsA` / `PartOf` / `UsedFor` / `RelatedTo` relations, and abstention stay in pure-symbolic-lm.

The pipeline, when both sides exist:

1. Bytes in an external encoding enter a named regular map and leave as characters in the core's grapheme alphabet, or as a triple in the packed layout.
2. The symbolic core runs on that input. This repository does not call it. A person, or a later program that lives in neither project's core, runs the two steps.
3. The core's output string or canonical JSON may enter another named regular map on the way out.
4. If the regular map fails, the pipeline stops with `unknown` and the transcriptor trace. It does not ask the core to repair a bad symbol.

Shared process, shared learned weights, and a code import in either direction are out of this proposal. A later change that wants an import has to be a change to the repository that would contain the import. This document only fixes the boundary: encoding in one repository, meaning in the other, regular relabeling at the seam.

The Kolmogorov note is the reason not to put a universal search on that seam. The symbolic core's value is the abstention and the named rule. A shortest-program bet would replace both.

## Next steps

These are the steps that would follow this document. They are not done here.

1. Freeze the acceptance examples. `KHOOR → IFMMP` under shift −2, `4B → 5C` under the hex shift of +1, and the wrap check `Y → B → Z` against `Y → Z`. Record them in a later change as the examples a table must meet.
2. Write the Caesar family and the hex shift as transition tables, still as data, and compare them by hand with those examples. Include the composition check: the −2 table is the composite of the two Caesar maps.
3. Write the trace record from the table above, including the three failure ids.
4. Add one negative example for the regular core: a bracketed string whose correct map needs unbounded depth. The regular map's job on that example is to refuse it or to leave it outside the core, not to approximate it.
5. Keep the Caesar polynomial beside the Caesar table, with the bounds written above. Enumerate it by hand inside the bounds and show it matches the table. Do not search integers outside the bounds.
6. When a packed triple is wanted, write a one-page spec in this repository: width, byte order, separator, and the pure-symbolic-lm commit whose string table the width was chosen for. Implement nothing until that page exists. Do not edit the other repository to add the packing.
7. Leave OpenFst, or any other transducer library, as a possible later tool for checking composition of the regular tables. Adopting it is an implementation decision. This proposal does not vendor it.

## Open points

- The word "Dianefontine" may be replaced. Until it is, the documents use Diophantine and say so.
- Which classical ciphers are bijections, and which erase or branch, has to be decided map by map. Only the bijections have inverses inside the regular core.
- A security proof is not a goal. If a map is meant to hide plaintext, the right prior art is proxy re-encryption or a standard cipher, and the map needs a threat model this proposal does not supply.
- Other mapping functions are allowed. Each one has to name its tier and its bound. The regular core remains the default because it is the level at which the worked examples actually live, and because it is closed under composition.
