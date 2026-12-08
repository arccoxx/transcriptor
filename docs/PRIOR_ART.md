# Prior art

This note says what was already known on 8 December 2026, when Aidan Collins's transcriptor was first described in public. The description itself is the [README](../README.md). The claim there is a framing: a text-processing circuit from one discrete symbol system to another, together with a Diophantine reading of the mapping function. The mechanisms below are older than that framing.

"Dianefontine" in the author's notes is read here as Diophantine, a polynomial equation solved in the integers. That reading is an assumption. The word remains the author's and may be revised.

## Finite-state transducers and rational relations

A finite-state transducer is a finite automaton whose transitions carry an input symbol and an output symbol. A path spells a pair of strings. The set of pairs is a relation between two free monoids.

A relation obtained this way is a **rational relation**. Rational relations are closed under union, concatenation, Kleene star, and relational composition. Composition is the operation that matches this project: given a map from alphabet A to alphabet B and a map from B to C, the composite is a map from A to C, and it is still rational. The intermediate string does not have to be stored as a separate result. The product construction builds it into the state.

They are not closed under intersection or complement. Equivalence of two arbitrary rational relations is undecidable. Equivalence of Mealy machines, the deterministic letter-to-letter case, is decidable, because it reduces to equivalence of finite automata.

Sources used here:

- Mehryar Mohri, [Finite-State Transducers in Language and Speech Processing](https://aclanthology.org/J97-2003/), *Computational Linguistics* 23(2), 1997. Author copy: [cl1.pdf](https://cs.nyu.edu/~mohri/pub/cl1.pdf).
- Mehryar Mohri, Fernando Pereira, and Michael Riley, [Weighted Finite-State Transducers in Speech Recognition](https://cs.nyu.edu/~mohri/pub/csl01.pdf). The author copy is the survey submitted to *Computer Speech and Language*. Composition, determinization, and minimization are the operations a weighted circuit would later need. This description does not use weights.
- Mehryar Mohri, [Weighted Finite-State Transducer Algorithms: An Overview](https://cs.nyu.edu/~mohri/pub/fla.pdf).
- Mikołaj Bojańczyk, [*Transducers*](https://www.mimuw.edu.pl/~bojan/papers/transducer-book/transducer-book-2026-06-25.pdf), draft of 25 June 2026. Theorem B.1.4 is closure of rational relations under composition. Section A.1.1 is decidable equivalence for Mealy machines. Theorem B.1.6 is undecidable equivalence for rational relations, by reduction from the Post correspondence problem.
- [Finite-state transducer](https://en.wikipedia.org/wiki/Finite-state_transducer), Wikipedia, for a short map of the terminology.

OpenFst is the open-source library that implements these operations.

- Cyril Allauzen, Michael Riley, Johan Schalkwyk, Wojciech Skut, and Mehryar Mohri, [OpenFst: A General and Efficient Weighted Finite-State Transducer Library](https://www.openfst.org/twiki/pub/FST/FstBackground/ciaa.pdf), CIAA 2007. The paper points at the project site, `openfst.org`. An automated fetch of the homepage stops on a Cloudflare check, so the stable links used here are this paper and the public source tree.
- Public source: [google-research/openfst](https://github.com/google-research/openfst).
- Michael Riley, Cyril Allauzen, and Martin Jansche, [OpenFst: An Open-Source, Weighted Finite-State Transducer Library and its Applications to Speech and Language](https://aclanthology.org/N09-4005/), NAACL 2009 demo.

The Caesar circuit in the README is a one-state Mealy machine. A periodic Vigenère key is a Mealy machine whose state is the key phase. Fixed-block radix conversion is a sequential transducer with bounded delay. None of these examples needs a new model.

## Mealy machines and Moore machines

A Mealy machine writes its output on the transition. The output depends on the current state and the input symbol. A Moore machine writes its output on the state. The output depends on the state entered.

A symbol-by-symbol cipher is the Mealy shape: read `K`, write `I`, stay in the single state. A Moore machine can realize the same sequential maps up to a delay of one symbol, by holding the input in the state and emitting on the next step. Both are finite automata. Both sit inside the rational relations.

- [Mealy machine](https://en.wikipedia.org/wiki/Mealy_machine), Wikipedia.
- [Moore machine](https://en.wikipedia.org/wiki/Moore_machine), Wikipedia.
- Bojańczyk, [*Transducers*](https://www.mimuw.edu.pl/~bojan/papers/transducer-book/transducer-book-2026-06-25.pdf), Part A, for composition and equivalence of Mealy machines.

## String rewriting and semi-Thue systems

A semi-Thue system is a set of rewrite rules `u → v` on strings. One step replaces a substring. A derivation is a chain of steps.

A rule that rewrites one symbol to one symbol, with no surrounding context, is a Mealy machine with one state. A rule whose context is a regular pattern is still in the finite-state family, though a starred context can force the output to wait. The letter-to-sound rules in pure-symbolic-lm are of that kind. See the architecture note.

Unrestricted rules are a different object. The word problem for a general semi-Thue system is undecidable. The system can simulate a Turing machine. That places unrestricted rewriting with the Diophantine tier below, not with the regular core. Using the word "rewriting" for the transcriptor does not by itself choose a tier. The rule shape does.

- [Semi-Thue system](https://en.wikipedia.org/wiki/Semi-Thue_system), Wikipedia.

## Cipher composition

Composing two encryption maps is function composition. If `E` and `F` are shifts, `F ∘ E⁻¹` is the direct map from `E`-ciphertext to `F`-ciphertext, and for Caesar shifts it is again a shift. The README computes one case: +3 ciphertext to +1 ciphertext by a shift of −2.

Claude Shannon, [Communication Theory of Secrecy Systems](https://pages.cs.wisc.edu/~rist/642-spring-2014/shannon-secrecy.pdf) (1949), already treats a cipher as a composable transformation and defines product constructions on secrecy systems. The algebraic cancellation in the Caesar example is school arithmetic, not a new cipher.

Composition of this kind still uses knowledge of both maps. For the Caesar pair, knowing the direct shift of −2 is knowing the difference of the keys. The intermediate plaintext is not written down. The information that plaintext carried between the two ciphers is still in the direct map. This description does not claim a secrecy gain.

## Format-preserving encryption and homomorphic encryption

Format-preserving encryption encrypts so that the ciphertext lives in the same set as the plaintext. A 16-digit string encrypts to a 16-digit string. The map stays inside a chosen domain. It does not, by itself, send one cipher's ciphertext to another cipher's ciphertext.

- Morris Dworkin, [NIST Special Publication 800-38G](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-38G.pdf), *Recommendation for Block Cipher Modes of Operation: Methods for Format-Preserving Encryption*, March 2016. CSRC record: [SP 800-38G](https://csrc.nist.gov/pubs/sp/800/38/g/final). DOI: [10.6028/NIST.SP.800-38G](https://doi.org/10.6028/NIST.SP.800-38G). The 2016 text specifies the modes FF1 and FF3.
- Revision 1 is still a public draft. The second public draft is [NIST SP 800-38G Rev. 1 (2pd)](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-38Gr1.2pd.pdf), with the CSRC record [here](https://csrc.nist.gov/pubs/sp/800/38/g/r1/2pd). Cite the 2016 publication as the issued recommendation. Treat later draft changes, including the treatment of FF3, as drafts.

Homomorphic encryption evaluates a function on ciphertexts and returns a ciphertext of the result, without a decryption in the middle. The result is still a ciphertext under the homomorphic scheme. It is not a translation into an unrelated encoding.

- Craig Gentry, [A Fully Homomorphic Encryption Scheme](https://crypto.stanford.edu/craig/craig-thesis.pdf), Stanford PhD thesis, 2009.
- [Homomorphic encryption: introduction](https://homomorphicencryption.org/introduction/), homomorphicencryption.org.

Both neighbors matter because they compute without exposing plaintext. The transcriptor's worked example is weaker and older: the plaintext cancels algebraically because both maps are shifts of the same alphabet.

## Proxy re-encryption

Proxy re-encryption is the closest cryptographic analogue of "encryption to encryption without an intermediate plaintext."

A proxy holds a re-encryption key, derived from the two parties' keys. It transforms a ciphertext encrypted to Alice into a ciphertext encrypted to Bob. It does not see the plaintext, and it does not receive either secret key. The schemes are built so that this transform exists. An arbitrary pair of codes does not acquire the property by being called a transcriptor.

- Matt Blaze, Gerrit Bleumer, and Martin Strauss, [Divertible Protocols and Atomic Proxy Cryptography](https://doi.org/10.1007/BFb0054122), EUROCRYPT 1998. Free full version, titled *Atomic Proxy Cryptography*: [proxy.pdf](https://www.mattblaze.org/papers/proxy.pdf). The paper's own caveat is that it is not clear the construction exists for every public-key scheme.
- Giuseppe Ateniese, Kevin Fu, Matthew Green, and Susan Hohenberger, *Improved Proxy Re-Encryption Schemes with Applications to Secure Distributed Storage*, NDSS 2005. IACR eprint [2005/028](https://eprint.iacr.org/2005/028).
- [Proxy re-encryption](https://en.wikipedia.org/wiki/Proxy_re-encryption), Wikipedia, for the later map of unidirectional, bidirectional, and key-private variants.

The transcriptor, as framed here, is a symbol-system circuit. It does not meet a proxy-re-encryption security definition. Where the map is a Caesar difference, there is no secret left between the two ciphertexts beyond that difference.

## Hilbert's tenth problem and the MRDP theorem

A set `S` of integers is Diophantine when some polynomial `P` with integer coefficients satisfies

```text
a ∈ S  ⇔  there exist integers x1, …, xn with P(a, x1, …, xn) = 0.
```

Hilbert's tenth problem asked for an algorithm that decides whether an arbitrary Diophantine equation has an integer solution. The answer is no.

The reason is the MRDP theorem, also called the DPRM theorem, after Martin Davis, Hilary Putnam, Julia Robinson, and Yuri Matiyasevich. A set of integers is Diophantine if and only if it is recursively enumerable. Every Diophantine set can be listed by a program. Every set a program can list is Diophantine. Matiyasevich closed the proof in 1970, using the Fibonacci sequence to give exponentiation a Diophantine definition, after Davis, Putnam, and Robinson had shown that exponential Diophantine equations already represent every recursively enumerable set.

Consequences that bind this project:

- The speculative step in the README, "a polynomial defines the symbol map," is a universal programming language once the polynomial is unrestricted.
- There is then no algorithm that decides whether an arbitrary such map is total, functional, or equivalent to another map. Those questions include Hilbert's tenth problem.
- A finite transducer cannot realize every recursively enumerable relation. The Diophantine tier is above the regular core, and above the context-free tier as well. [docs/CHOMSKY.md](CHOMSKY.md) draws that line.
- A bounded special case can still be a finite table. The Caesar polynomial in the README, with `y` restricted to `0 … 25`, is a table of 26 rows. The bound is what keeps it a circuit.

Sources:

- Bjorn Poonen, [Undecidability in Number Theory](https://math.mit.edu/~poonen/papers/h10_notices.pdf), *Notices of the American Mathematical Society*. States the DPRM theorem for subsets of the integers and the reduction through exponential Diophantine equations.
- Martin Davis, [Hilbert's Tenth Problem is Unsolvable](https://www.math.umd.edu/~laskow/Pubs/713/Diophantine.pdf), *American Mathematical Monthly* 80 (1973). Theorem 8.1 in that text: a set is Diophantine if and only if it is recursively enumerable.
- [Hilbert's tenth problem](https://en.wikipedia.org/wiki/Hilbert%27s_tenth_problem) and [Diophantine set](https://en.wikipedia.org/wiki/Diophantine_set), Wikipedia.

## What the framing adds

The items above already cover direct maps between symbol systems, composition that eliminates an intermediate string, ciphertext-to-ciphertext transforms with a security definition, and the computability of Diophantine definitions.

The contribution on record is the framing. Collins describes the direct map as a text-processing circuit: alphabets in, alphabets out, a trace of the transition, and an abstention when the symbol is outside the map. He connects that circuit to Diophantine equations as one family of mapping functions, and he allows that other functions may work. The connection is real as mathematics, and MRDP says it is a connection to arbitrary computation unless it is restricted. Making that restriction explicit is part of the framing, not a theorem that the unrestricted equation is a practical circuit.

This note does not claim a new transducer model, a new cipher, or a new re-encryption scheme.
