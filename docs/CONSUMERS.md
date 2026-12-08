# Consumers

The core circuit and the language scope live only in [arccoxx/transcriptor](https://github.com/arccoxx/transcriptor). The pull request that adds them targets that repository's `main`: [pull request 2](https://github.com/arccoxx/transcriptor/pull/2). The concept notes on [pull request 1](https://github.com/arccoxx/transcriptor/pull/1) are the same repository and the same base branch. None of this design is a change to [arccoxx/pure-symbolic-lm](https://github.com/arccoxx/pure-symbolic-lm).

## Roles

Transcriptor is the substrate. It names alphabets, holds transition tables, composes finite-state maps, and tags each map with a Chomsky level. The regular level is the accelerator card in [docs/CORE_CIRCUIT.md](CORE_CIRCUIT.md). The family `T(Σ_in, Σ_out, level)` is [docs/LANGUAGE_SCOPE.md](LANGUAGE_SCOPE.md).

[arccoxx/pure-symbolic-lm](https://github.com/arccoxx/pure-symbolic-lm) is a consumer of that substrate. It may cite this repository, and it may later import a released transcriptor as a dependency. The import is a dependency edge. The consumer does not contain transcriptor's implementation: not the transition-table engine, not FST composition, and not the card. Those stay in this repository.

The dependency is not present today. On pure-symbolic-lm `main` at [`7bec7c4`](https://github.com/arccoxx/pure-symbolic-lm/tree/7bec7c4cf94ff674237dd075c8c3f9e5363c6a46) (8 December 2026), letter-to-sound and ontology lookup are that repository's own code and data. Nothing there vendors this design.

## What transcriptor exposes

Three concepts, and one failure.

**Alphabet spec.** A named input alphabet and a named output alphabet, each finite, plus the identity of each symbol. When the raw code is wider than the table columns, the spec includes the decoder that maps a code onto a column. A 26-letter cipher, a byte alphabet, and a phoneme inventory are different instances of this spec. The size is a parameter of `T(Σ_in, Σ_out, level)`.

**Transition tables and composition.** A cell is `(state, input symbol) → (next state, output)`. Letter-to-letter maps are Mealy tables. Composition is either a pipeline of two tables or one product table, as drawn in the core-circuit note. The consumer asks for the composed map. It does not rebuild the product.

**Level tier.** Every map is tagged `regular`, `context-free`, `context-sensitive`, or `recursively-enumerable`. The card runs the regular tier. A higher tier names the extra memory (a stack, a linear tape, or the host). A regular table is not a stand-in for a stack.

**Trap.** If the symbol or the state is outside the loaded table, the substrate stops and reports the offset. It does not invent an output symbol. What that trap means in a lexicon or an ontology is the consumer's decision.

## What the consumer supplies

The consumer supplies the content of a map and the meaning of the symbols. The substrate supplies the machine that runs a map once that content is written as tables.

**Letter-to-phoneme.** The consumer's phoneme layer is a finite table of letter-to-sound rules with regular left and right context, first match wins. The code on the commit above is [`pslm/core/phonemes.py`](https://github.com/arccoxx/pure-symbolic-lm/blob/7bec7c4cf94ff674237dd075c8c3f9e5363c6a46/pslm/core/phonemes.py). The intended use of the substrate is to run that layer as a finite-state transducer: the consumer supplies the letter alphabet, the phoneme alphabet, and the rules; transcriptor supplies the transducer and, when two such maps are chained, the composition. The rules remain the consumer's data. Copying a transducer implementation into `pslm/` is the relationship this note rules out.

**Bit-string proposition encoding.** The consumer stores an ontology edge as an integer triple `(subject, relation, object)` over a string table. The traversal is [`pslm/core/ontology.py`](https://github.com/arccoxx/pure-symbolic-lm/blob/7bec7c4cf94ff674237dd075c8c3f9e5363c6a46/pslm/core/ontology.py). A packed bit string is a regular relabeling of that triple: fixed-width fields, a stated width, the same string-table version. The consumer supplies field order, width, and the table version. Transcriptor supplies the map between the decimal triple and the bytes. Whether an edge is true, missing, or a contradiction stays in the consumer. The substrate does not look up `IsA`.

**Level choice.** Letter-to-phoneme with regular context, and a fixed-width packing of three integers, are regular instances. If a later encoding nests at unbounded depth, the consumer asks for a higher tier. It does not ask the regular card to approximate a stack.

**Abstention policy.** The consumer's contract, stated in its [README](https://github.com/arccoxx/pure-symbolic-lm/blob/7bec7c4cf94ff674237dd075c8c3f9e5363c6a46/README.md), is that a miss yields `unknown`, and a recorded ontology conflict can yield `contradiction`. Those words are the consumer's. A substrate trap is only "this table does not accept this symbol." The consumer may map a trap onto `unknown`. It may also refuse to call the table. The substrate does not emit `contradiction`.

## What neither repository does

| | transcriptor | pure-symbolic-lm |
| --- | --- | --- |
| Owns | Alphabet specs, transition tables, FST composition, the level tag, the card | Letters, phoneme rules, phrasebook, definitions, ontology triples, its own trace and abstention |
| May later | Publish a dependency the consumer can import | Import that dependency and pass it tables |
| Does not | Import the consumer, or store its rules or graph | Contain the transducer engine, the composition construction, or the card |

A future import is a change made in pure-symbolic-lm, in that repository, when someone there chooses it. It is not part of this pull request, and this pull request does not edit that repository.

## Update 2026-12-08: vendoring

This section is later than the text above. It supersedes the earlier sentences that say the consumer does not contain the transducer implementation, and that no vendored copy is present.

pure-symbolic-lm now vendors a duplicate of the transcriptor core at `vendor/transcriptor/`. The copy covers the alphabet spec, transition tables, transducer composition, and the Chomsky-level tiers. For that repository those vendored bytes are the runtime source of truth, so the consumer has zero external dependency at runtime.

The substrate and consumer roles still hold as a concept. Transcriptor remains the design home of the core. pure-symbolic-lm remains a consumer of it. What changed is the delivery: the consumer carries a pinned duplicate instead of importing a package.

Sync direction and the pin are recorded in [`vendor/transcriptor/UPSTREAM.md`](https://github.com/arccoxx/pure-symbolic-lm/blob/4f43a471ef1be5c8766103713e7a37515f4d2953/vendor/transcriptor/UPSTREAM.md) on pure-symbolic-lm branch `cursor/vendored-transcriptor-963f` at `4f43a47`. That file says the vendored bytes are the source of truth for pure-symbolic-lm, and the policy is to mirror that copy back upstream, because this repository had no library code when the copy was written.

Another agent is writing that code and may open a mirror pull request here that adds the same code under `src/`. This note does not add that code. This pull request still does not edit pure-symbolic-lm.

## Update 2026-12-08: the substrate now has the code

`src/transcriptor` is the implementation. pure-symbolic-lm was not modified. Held-out v2 from that repository at `9f2c911` (sha256 `1d4003fe0ce6a1308bb52237ed39daae7d049fd8637958d85cfb14d1aeceb275`, 54 items) is copied under `benchmarks/fixtures/` so the score can be re-run. Spelling-to-sound is the NRL table compiled to two flat transducers and checked against the regex scan. Phrasebook, morphology, and one-hop ontology are tries. On this machine the flat maps reproduced the symbolic engine's held-out score exactly. The published three-decimal figure 0.852 is 46/54 rounded. This run's exact fraction is in `BENCHMARKS.md`. The reservoir number 0.519 was not re-fit here; the blocker is in `AUDIT.md`.
