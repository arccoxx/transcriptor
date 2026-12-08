# transcriptor

**First public description.** 8 December 2026. Aidan Collins.

The transcriptor is a circuit that maps one encryption or encoding directly onto another. It treats text as a transformation between discrete symbol systems. The symbols go in, symbols in the target system come out, and the circuit is the mapping.

Collins first wrote the mapping down as what he called a "Dianefontine" equation. This description reads that word as **Diophantine**: a polynomial equation with integer coefficients, solved in the integers. The term is the author's and may be revised. He also holds that other mapping functions may work. The examples below use the functions that are easy to check by hand. The Diophantine sketch is marked as speculative.

The claim in this description is a **framing**: a text-processing circuit, with a Diophantine connection, aimed at mappings from one symbol system to another. Finite-state transduction already maps one symbol system to another. Cipher composition and proxy re-encryption already move from one ciphertext toward another. Those results are prior art. They are summarized below and written out in [docs/PRIOR_ART.md](docs/PRIOR_ART.md). This page does not claim them.

This repository is documentation only. It has no implementation. It is a separate project from [arccoxx/pure-symbolic-lm](https://github.com/arccoxx/pure-symbolic-lm). Nothing here changes that repository.

## The circuit, in plain words

An encoding assigns strings to strings. A Caesar cipher assigns `HELLO` to `KHOOR`. Another Caesar cipher assigns `HELLO` to `IFMMP`. The ordinary way to go from the first ciphertext to the second is to undo the first cipher, hold the plaintext, and apply the second cipher.

For these two ciphers the plaintext cancels. The direct map on ciphertext symbols is itself a Caesar shift, by the difference of the two shifts. A finite-state machine with one state per key position can apply that map one symbol at a time. That machine is the transcriptor in the small. It is the same kind of machine as a Mealy transducer. The framing is to treat this direct map as the object of interest: a circuit from alphabet to alphabet, with a trace of which transition fired, and an explicit failure when a symbol is outside the alphabet.

Two limits belong in the first description.

- The cancellation is algebraic. Anyone who knows both shifts can write the direct map down. Publishing the map publishes the relationship between the two ciphertexts. This page is not a cryptosystem and not a security claim. The construction that maps ciphertext under one key to ciphertext under another key, with a real security definition and without the plaintext, is proxy re-encryption. See the prior-art note.
- A one-time pad does not cancel unless the pad is supplied as a second input. A finite circuit independent of the pad does not exist for that case. A periodic key still does: the key phase is a finite piece of state.

## A worked example

Alphabet `A`–`Z`, positions `0`–`25`, arithmetic mod 26.

| plaintext | H | E | L | L | O |
| --- | --- | --- | --- | --- | --- |
| Caesar +3 | K | H | O | O | R |
| Caesar +1 | I | F | M | M | P |

`HELLO` enciphers to `KHOOR` at shift +3 and to `IFMMP` at shift +1. The direct map from the +3 alphabet to the +1 alphabet is a shift of −2:

| +3 symbol | K | H | O | O | R |
| --- | --- | --- | --- | --- | --- |
| shift −2 | I | F | M | M | P |

`KHOOR` goes to `IFMMP`. The plaintext string is not an input to that step. It is shown here only so the arithmetic can be checked. The same shape works on a 16-symbol hex alphabet: a shift of +1 sends `4` to `5` and `B` to `C`, so `4B` goes to `5C`.

A fixed-block change of radix is still this kind of machine. Two hex digits are one byte, and base64 emits four characters for three bytes. A transducer with a bounded buffer and some empty outputs realizes that regrouping. The buffer size is fixed by the block geometry, so the machine stays finite-state. Unbounded nesting, such as brackets that must match at arbitrary depth, is the point where a finite memory is no longer enough. That boundary is the subject of [docs/CHOMSKY.md](docs/CHOMSKY.md).

A periodic Vigenère key is still finite-state. The state is the position in the key. The Caesar example is the one-state case.

## A Diophantine sketch (speculative)

Number the letters `A = 0` through `Z = 25`. The Caesar +3 pairs `(x, y)` are the integer solutions of

```text
y - x - 3 - 26k = 0
```

with `x` and `y` in `0 … 25` and `k` an integer. For `H → K`, `x = 7`, `y = 10`, `k = 0`. For `Y → B`, `x = 24`, `y = 1`, `k = -1`. The auxiliary `k` is not a symbol the circuit prints.

This equation is a Caesar cipher written as a polynomial. It does not do more than the one-state transducer above. The speculative step is the hope that a richer polynomial, with more auxiliary integers, could name a more interesting symbol-to-symbol map. That hope is not a theorem of this description.

It is also the point at which the framing leaves the finite circuit. By the MRDP theorem, the sets definable by existential integer polynomial equations are exactly the recursively enumerable sets. An unrestricted Diophantine map can therefore express arbitrary computation, and there is no algorithm that decides every such equation. The details, and the reason to keep that tier bounded or not to run it, are in [docs/PRIOR_ART.md](docs/PRIOR_ART.md) and [docs/CHOMSKY.md](docs/CHOMSKY.md).

## Prior art, in short

The full note is [docs/PRIOR_ART.md](docs/PRIOR_ART.md). The verdict:

- A finite-state transducer realizes a rational relation between two free monoids. Rational relations are closed under composition, which is the formal version of "map alphabet A to alphabet C by composing the two maps." Mehryar Mohri's papers and the OpenFst library are the working form of that theory. Mealy machines and Moore machines are the deterministic one-symbol cases. The Caesar circuit is a Mealy machine.
- A semi-Thue system is a string rewriting system. One-symbol rewriting is again a finite-state map. Unrestricted rewriting can simulate a Turing machine, so it sits with the Diophantine tier, not with the regular core.
- Composing two ciphers is ordinary function composition. Claude Shannon treated ciphers as composable transformations in 1949. For many classical ciphers the intermediate plaintext cancels, as in the example above.
- Format-preserving encryption (NIST SP 800-38G) stays inside a chosen symbol domain. Homomorphic encryption computes on ciphertext and returns ciphertext. Proxy re-encryption transforms ciphertext under one key into ciphertext under another key without the plaintext. That last one is the closest cryptographic analogue of "encryption to encryption without an intermediate." It is defined for schemes built to allow it, and it comes with a re-encryption key. It is not a general text circuit for arbitrary codes.
- Hilbert's tenth problem is undecidable because Diophantine sets are exactly the recursively enumerable sets (the MRDP theorem). That fact is why a Diophantine framing of the circuit is much stronger than a finite transducer, unless the polynomial and the search are restricted.

What Collins is putting on the record is the framing: take the direct map as a text-processing circuit, keep a trace, abstain when the map does not apply, and treat Diophantine equations as one candidate family of mapping functions, with the computability consequence kept in view. Novelty is not claimed for transduction, for cipher composition, or for re-encryption.

## Where the circuit sits

For symbol-by-symbol maps and fixed-size blocks, the transcriptor is a **regular** relation: a finite-state transducer. Those relations are closed under composition. Context-free power, a pushdown transducer, is the right extra tier only when the encoding has unbounded nesting. Pushdown transductions are not closed under composition in general. An unrestricted Diophantine map is recursively enumerable, which is above context-free. [docs/CHOMSKY.md](docs/CHOMSKY.md) states this as a three-layer architecture: a regular core, an optional pushdown tier, and a Diophantine tier that stays general and undecidable unless it is bounded.

## Compression and raw bit strings

Next-token prediction is compression: the log loss of a predictor is the expected code length. Solomonoff induction meets that objective for every computable source, in the limit, and it is not computable. A transformer meets a restricted form of the same objective inside a fixed architecture. The pure-symbolic core of pure-symbolic-lm meets neither search: it applies hand-written rules, stores no learned parameters, and answers `unknown` when no rule fires. [docs/KOLMOGOROV.md](docs/KOLMOGOROV.md) compares the three. Operating on raw bits does not by itself produce a stronger model. The hypothesis class does.

## Proposed architecture

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) is a proposal, not code. The regular core is an explicit transition table with a trace and a hard failure on symbols outside the alphabet. The pushdown tier is optional and is not composed blindly with the core. The Diophantine tier is a bounded specification, or it is not an algorithm.

A later interoperation with pure-symbolic-lm would be a pipeline across the two repositories. That core publishes propositions as a string table plus integer triples `(subject, relation, object)`, and it publishes input characters as grapheme trace steps. It does not publish a separate packed bit-string format. A fixed-width packing of those triples is a regular relabeling, which is the regular tier's job. Semantic lookup stays in the other repository.

## Documents

| document | what it settles |
| --- | --- |
| [docs/PRIOR_ART.md](docs/PRIOR_ART.md) | What is already known, and what the framing adds |
| [docs/KOLMOGOROV.md](docs/KOLMOGOROV.md) | Solomonoff, compression, transformers, and the symbolic core |
| [docs/CHOMSKY.md](docs/CHOMSKY.md) | Regular core, optional pushdown, undecidable Diophantine tier |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Proposed layers, failure rule, interoperation, next steps |

## Implementation (2026-12-08)

This section is later than the sentence above that says the repository is documentation only. The runnable core is `src/transcriptor`, standard library only except a lazy NumPy import in the flat-table batch path. Tests: `PYTHONPATH=src python -m unittest discover -s tests`. Held-out numbers and the run command are in `BENCHMARKS.md`. What was executed, and what was not, is in `AUDIT.md`. The regular-tier optimality argument is `docs/OPTIMALITY.md`. The one-paragraph description that was on the accelerator branch stays: the transcriptor is a circuit that maps one encoding or encryption directly to another, treating text as a transformation between discrete symbol systems. Concept and architecture by Aidan Collins.
