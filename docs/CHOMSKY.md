# Chomsky hierarchy

The transcriptor maps strings to strings. The Chomsky hierarchy classifies the languages and relations those maps can define, by the memory the machine is allowed. This note places the circuit. The conclusion is in the last section. The priors are in [docs/PRIOR_ART.md](PRIOR_ART.md).

## The hierarchy, only as far as this project needs it

Noam Chomsky's hierarchy orders grammars by the restrictions on their rules. The matching machines are the ones that matter here. A standard map of the four levels is the [Chomsky hierarchy](https://en.wikipedia.org/wiki/Chomsky_hierarchy) article.

| language class | machine | memory |
| --- | --- | --- |
| Regular | Finite automaton | A finite set of states |
| Context-free | Pushdown automaton | A finite state plus one stack |
| Context-sensitive | Linear-bounded automaton | A tape bounded by a constant times the input length |
| Recursively enumerable | Turing machine | An unbounded tape |

A **transduction** is a relation between strings, not a set of strings. The same ladder applies, with output written alongside the read:

- Rational relations, realized by finite-state transducers, sit on the regular level. They are closed under composition. Mikołaj Bojańczyk, [*Transducers*](https://www.mimuw.edu.pl/~bojan/papers/transducer-book/transducer-book-2026-06-25.pdf), Theorem B.1.4. Equivalence is decidable for Mealy machines and undecidable for arbitrary rational relations (Theorem B.1.6 in the same draft).
- Pushdown transducers sit on the context-free level. The domain of a pushdown transduction is context-free. Context-free languages are not closed under intersection ([Context-free language](https://en.wikipedia.org/wiki/Context-free_language)). Two stacks are a Turing machine. Composition of two pushdown transductions is therefore not a pushdown transduction in general.
- Visibly pushdown transducers are a restricted stack machine: the input symbol decides whether the stack pushes, pops, or stays. They extend finite-state transducers and recognize nested structure such as brackets. They are still not closed under composition. A further restriction, well-nested output, restores closure. Emmanuel Filiot, Jean-François Raskin, Pierre-Alain Reynier, Frédéric Servais, and Jean-Marc Talbot, [Visibly Pushdown Transducers](https://pageperso.lis-lab.fr/~pierre-alain.reynier/publis/jcss18.pdf), *Journal of Computer and System Sciences*, 2018. DOI: [10.1016/j.jcss.2018.05.002](https://doi.org/10.1016/j.jcss.2018.05.002). The conference version states the same closure boundary: [mfcs10.pdf](https://pageperso.lis-lab.fr/~pierre-alain.reynier/publis/mfcs10.pdf).
- Functionality and equivalence are undecidable for general pushdown transductions. For the visibly pushdown subclass, functionality is decidable and equivalence of functional transducers is decidable. Filiot, Raskin, Reynier, Servais, and Talbot, [On Functionality of Visibly Pushdown Transducers](https://arxiv.org/abs/1002.1443), arXiv:1002.1443.
- Unrestricted rewriting and unrestricted Diophantine definitions sit at the recursively enumerable level. See the MRDP theorem in the prior-art note.

The context-sensitive level is real and is not a tier in the proposal below. The project does not have an example that needs a linear bounded tape and does not need a full Turing machine. Inventing a tier for it would be decoration.

## What the worked example requires

The Caesar map in the README reads one letter and writes one letter. The state set has one element. That is a regular relation. The hex shift `4B → 5C` is the same, on a 16-symbol alphabet.

A periodic Vigenère key adds one state per key position. The state set is still finite. Still regular.

Regrouping hex into base64 uses a buffer whose size is fixed by the block: 24 bits covers three bytes and four base64 characters. A finite transducer may write nothing on some steps while the buffer fills, then write several symbols. Bounded delay keeps the relation rational. Bojańczyk's draft treats Mealy machines as the letter-to-letter case and rational functions as the case that allows a variable but finitely described delay. The block converter is in that larger regular class. It is not context-free.

## When a stack is actually required

A stack is required when the encoding nests without a fixed depth.

- Brackets, or begin and end markers, that must match at arbitrary depth.
- A length prefix that introduces a block which itself contains length prefixes, with no bound on the depth.
- A derivation in a context-free grammar, pretty-printed, that has to be rebracketed rather than relabeled.

A visibly pushdown transducer fits the case where the symbols themselves say whether to push or pop. That is the honest model for a bracketed encoding. It is optional. The Caesar circuit does not become more correct by being placed on a stack.

Composition is the reason the stack stays optional rather than becoming the core. The regular tier is closed under composition, so a library of symbol maps can be chained and the chain is still a finite transducer. The pushdown tier is not closed under composition. Chaining two nested encodings can leave the tier. The well-nested restriction recovers closure and should be the only pushdown variant considered if two nested maps ever have to be composed. Even then, the regular core should remain the path that new maps join by default.

Equivalence has the same shape. Two one-state Caesar tables can be checked for equality by comparing 26 rows. Two arbitrary pushdown transducers cannot be checked by any algorithm that always halts.

## Where the Diophantine framing lands

A Diophantine definition picks out a set of integers by the existence of auxiliary integers satisfying a polynomial equation. The MRDP theorem says those sets are exactly the recursively enumerable sets. Bjorn Poonen, [Undecidability in Number Theory](https://math.mit.edu/~poonen/papers/h10_notices.pdf). Martin Davis, [Hilbert's Tenth Problem is Unsolvable](https://www.math.umd.edu/~laskow/Pubs/713/Diophantine.pdf).

A symbol map can be coded as a set of integers, by numbering the strings. An unrestricted polynomial definition of that set can therefore name relations that are not regular, not context-free, and not decidable. Hilbert's tenth problem is the special case of asking whether any output exists.

The Caesar polynomial in the README does not use that power. With `y` confined to `0 … 25`, the existential quantifier ranges over a finite set of residues, and the map is a table. The tier comes from the quantifier and the lack of a bound, not from the word "polynomial."

So the Diophantine framing is not a claim that the circuit is context-free. Left open, it is a claim that the circuit is an arbitrary program. The architecture keeps it as a third tier and requires a bound before anything runs.

## The three tiers

| tier | machine | maps it is for | composition | what can be decided | role |
| --- | --- | --- | --- | --- | --- |
| Regular core | Finite-state transducer. Mealy or Moore when one symbol is written per step | Symbol-to-symbol ciphers, finite key phase, fixed-size blocks, bounded delay | Closed. The composite is another finite transducer | Mealy equivalence is decidable. Equivalence of arbitrary rational relations is not | Default path for every map in the worked examples |
| Pushdown, optional | Pushdown transducer. Visibly pushdown when the symbols mark the stack motion. Well-nested if two such maps must compose | Unbounded matched nesting: brackets, nested length prefixes | Not closed in general. Well-nested visibly pushdown transducers regain closure | Functionality and equivalence are undecidable for general pushdown transducers. Functional visibly pushdown transducers have decidable equivalence | Used only when a regular map has been shown to be insufficient for that encoding |
| Diophantine | A polynomial equation and an existential search over the integers. Unbounded, this is a Turing-complete definition (MRDP) | Whatever an arbitrary program can eventually list | Composes, in the sense that programs compose | Hilbert's tenth problem is undecidable. Totality, functionality, and equivalence are undecidable for the unrestricted class | A specification language. Executable only with an explicit bound on degree, variables, and the search. Otherwise it is a computability remark |

## Conclusion

The transcriptor, for the maps that motivated the worked example, sits at the **regular** level. It is a finite-state transduction. That class is closed under composition, which is the property a library of encoding-to-encoding maps needs.

It needs context-free power only for encodings with unbounded nesting. That power is a pushdown transducer, and it is an optional tier because composition and equivalence become much harder. A visibly pushdown transducer is the precise tool when the nesting is marked in the alphabet. It is still not the core.

The Diophantine framing does not stop at context-free. Through the MRDP theorem it describes every recursively enumerable relation, unless the equation is restricted. The restriction is mandatory if the tier is ever to be run. The proposal is the table above: regular core, optional pushdown tier, Diophantine tier kept general and undecidable until a bound is written down.
