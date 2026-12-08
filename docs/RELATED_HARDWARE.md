# Related hardware

These machines and papers are prior art and neighboring hardware. None of them is claimed as the transcriptor, and the accelerator in [docs/CORE_CIRCUIT.md](CORE_CIRCUIT.md) is not claimed as their invention either. The mathematical prior art for transducers and for ciphertext-to-ciphertext maps is the concept note's prior-art page: [docs/PRIOR_ART.md on the documentation branch](https://github.com/arccoxx/transcriptor/blob/cursor/transcriptor-concept-docs-9024/docs/PRIOR_ART.md).

## Micron Automata Processor

The closest published chip to a hardware regular-language fabric is Micron's Automata Processor.

Paul Dlugosch, Dave Brown, Paul Glendenning, Michael Leventhal, and Harold Noyes, "An Efficient and Scalable Semiconductor Architecture for Parallel Automata Processing," *IEEE Transactions on Parallel and Distributed Systems*, 2014, DOI 10.1109/TPDS.2014.8. The publisher page for that DOI does not return the article to an unauthenticated client here, so the description below follows the open overview that cites it: Ke Wang, Kevin Angstadt, Chunkun Bo, Nathan Brunelle, and coauthors, [An Overview of Micron's Automata Processor](https://www.cs.virginia.edu/~skadron/Papers/wang_APoverview_CODES16.pdf), CODES 2016, from Kevin Skadron's group at the University of Virginia.

What the 2014 paper states:

- A non-von-Neumann fabric that implements nondeterministic finite automata directly, aimed at regular expressions and other pattern automata.
- The input symbol is handled the way a DRAM row address is handled. An 8-bit symbol is decoded (8 to 256) and presented to the array. Many automata see the same symbol at once.
- The column side of a normal memory is replaced by a routing matrix that turns element activation into the next set of active states. That is an NFA step, not a single Mealy state register.
- The design discussed in the paper is derived from DDR3, with an 8-bit interface, and the authors describe processing 8-bit symbols at 1 Gbps per chip for rules that fit.
- Counters on the chip take some patterns past a pure NFA. The paper says so. PCRE backreferences, lookahead, and lookbehind do not fit the NFA and are left to software postprocessing.

So the Automata Processor is evidence that a regular-language accelerator is a real semiconductor object, and it is evidence for the NFA side of the tradeoff in the core-circuit note. The card proposed here is the other side of that tradeoff: one deterministic state register and a dense transition SRAM. The proposal does not restate Micron's routing matrix, element count, or bus as its own.

## Natural Intelligence Systems

Natural Intelligence Systems is a later company in the same circle of people, not a second publication of the Automata Processor.

The company's about page, as captured on 7 December 2024, names Paul Dlugosch as CEO and describes software and hardware meant to emulate pattern-based learning in the style of the brain, under the heading of a neuromorphic system: [Internet Archive capture](https://web.archive.org/web/20241207212845/https://www.naturalintelligence.ai/about/). Dlugosch is the lead author of the Automata Processor paper above, there affiliated with Micron. The about page does not describe an NFA fabric, a transition SRAM, or a symbol-broadcast array, and it does not say the company ships the Automata Processor.

The live hostname presented a TLS certificate that does not match, so this note cites the archive capture that resolves. Trade-press accounts of a Micron spin-out were not usable as citations here. The related-work claim that does survive is the narrow one: a neuromorphic, pattern-oriented company led by the Automata Processor's lead author. That is a successor in personnel and in ambition. It is not a specification of this card, and it is not claimed as this project's invention.

## FPGA regular-expression engines

Compiling a regular expression to an NFA and placing that NFA in FPGA lookup tables is a published method from 2001. Reetinder P. S. Sidhu and Viktor K. Prasanna, "Fast Regular Expression Matching Using FPGAs," FCCM 2001. DOI: [10.1109/FCCM.2001.22](https://doi.org/10.1109/fccm.2001.22). One text character per clock, with the NFA in the fabric, is the result they report, against a DFA whose memory can blow up.

That is the same regular layer as the proposed card, realized in reconfigurable gates instead of a fixed transition SRAM. An FPGA can also hold the deterministic table from the core-circuit note: the SRAM blocks on the FPGA are the transition memory, and the surrounding logic is the decoder, the state register, and the output encoder. Choosing an FPGA as the first embodiment would be an implementation decision. This repository does not make it.

## FPGA soft-cores

A soft-core is an ordinary instruction processor synthesized into the FPGA. It is the host in the block diagram, or a small stand-in for the host, not the finite-state fabric.

- AMD documents MicroBlaze as a RISC soft processor in [UG984](https://docs.amd.com/r/en-US/ug984-vivado-microblaze-ref).
- RISC-V soft-cores implement the RISC-V instruction sets. The specification set is at [riscv.org/technical/specifications](https://riscv.org/technical/specifications/).
- Intel's Nios II is the corresponding soft-core family on Intel FPGAs. A stable vendor PDF for it did not return a clean document to this client, so it is named and not linked.

These cores fetch instructions, have a register file, and run non-regular programs. They are how a board falls back when the pattern needs a stack or a search. They are not a Mealy datapath, even when they sit in the same FPGA as one.

## Intel Loihi

Loihi is a neuromorphic research chip. It is not a finite-state transducer and not a regex engine. It belongs in this note so that "non-von-Neumann accelerator" is not mistaken for "regular-language card."

Open descriptions, which cite Mike Davies and colleagues, "Loihi: A Neuromorphic Manycore Processor with On-Chip Learning," *IEEE Micro*, 2018:

- [Mapping and Validating a Point Neuron Model on Intel's Neuromorphic Hardware Loihi](https://arxiv.org/abs/2109.10835) reports the chip as an asynchronous spiking network: 128 neuromorphic cores, 1024 neural units per core, and three x86 cores for management, with synapses, compartments, and on-chip learning rules.
- [Efficient Video and Audio Processing with Loihi 2](https://arxiv.org/abs/2310.03251) describes Loihi 2 as a mesh of asynchronous neuron cores that exchange spike messages, with programmable neuron microcode and embedded processors for I/O and management. Communication is spikes, not a `(state, symbol)` lookup.

A spiking core updates neural state from events. It does not implement the transition-table step in the core-circuit note, and it does not decide membership in a regular language by construction. Citing it here is a boundary: another accelerator exists, and it accelerates a different model.

## Transducers and proxy re-encryption

The hardware card implements a relation that formal language theory already named.

- A finite-state transducer realizes a rational relation. Mehryar Mohri, [Finite-State Transducers in Language and Speech Processing](https://aclanthology.org/J97-2003/), *Computational Linguistics*, 1997. Composition, determinization, and minimization of the weighted case are surveyed in [Weighted Finite-State Transducer Algorithms](https://cs.nyu.edu/~mohri/pub/fla.pdf). The proposed product table and the proposed pipeline are the hardware image of that composition. OpenFst is the software library: Allauzen, Riley, Schalkwyk, Skut, and Mohri, [OpenFst: A General and Efficient Weighted Finite-State Transducer Library](https://www.openfst.org/twiki/pub/FST/FstBackground/ciaa.pdf), CIAA 2007.
- A Mealy machine is the letter-to-letter deterministic case. The card's state register plus output field is that machine. [Mealy machine](https://en.wikipedia.org/wiki/Mealy_machine).
- Proxy re-encryption is the cryptographic analogue of "ciphertext under one key to ciphertext under another, without the plaintext," and it is not this card. Matt Blaze, Gerrit Bleumer, and Martin Strauss, the full version [Atomic Proxy Cryptography](https://www.mattblaze.org/papers/proxy.pdf), and Ateniese, Fu, Green, and Hohenberger, IACR eprint [2005/028](https://eprint.iacr.org/2005/028). A Caesar difference loaded as a Mealy table does not meet that definition. The prior-art note on the documentation branch says the same thing for the mathematical framing.

The regular card can store a classical cipher's symbol map. It does not become a re-encryption scheme by doing so.
