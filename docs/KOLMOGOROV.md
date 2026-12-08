# Kolmogorov complexity, compression, and the symbolic core

The question this note answers:

Is operating on raw bit strings, in the Solomonoff and Kolmogorov sense, a path to a model more powerful than a transformer, because it takes the transformer's objective and treats it as a pure computational goal? Next-token prediction is compression. The training loss is a log loss, and a log loss is an expected code length.

The short answer is that the objective is already computational, and sharing it does not pick a model class. Solomonoff induction optimizes that objective over all computable sources, and the optimizer is not computable. A transformer optimizes it inside one parameterized family. The pure-symbolic core of [pure-symbolic-lm](https://github.com/arccoxx/pure-symbolic-lm) does not optimize it. It applies hand-written rules and abstains. Raw bits are a universal alphabet. They are not an extra source of power.

The transcriptor is a map between alphabets. It is not an induction engine. This note is here because a Diophantine map, left unrestricted, is strong enough to express the searches discussed below, and because a later pipeline might feed bit strings into the symbolic core. See [docs/ARCHITECTURE.md](ARCHITECTURE.md).

## Solomonoff induction is optimal in the limit, and it is not computable

Ray Solomonoff, [A Formal Theory of Inductive Inference, Part I](https://raysolomonoff.com/publications/1964pt1.pdf) and [Part II](https://raysolomonoff.com/publications/1964pt2.pdf), *Information and Control*, 1964, defines a universal prior: the probability of a sequence is the sum, over all programs that output it, of `2` to the minus the program length. Prediction is conditioning that prior on the bits seen so far.

For a computable source, the predictions converge to the source's own conditional probabilities. Marcus Hutter, [New Error Bounds for Solomonoff Prediction](https://www.hutter1.net/ai/perrbnd.pdf) (IDSIA-11-00, 2000), records Solomonoff's 1978 estimate in plain terms: the total mean squared distance between Solomonoff's predictive probabilities and the informed predictor, which knows the true source, is bounded by the Kolmogorov complexity of that source. In the same note the relative-entropy term sits under `ln 2 · K(μ) + O(1)`. If the informed predictor makes only finitely many errors on a computable source, Solomonoff's predictor does too. The same circle of results is surveyed in Hutter, [General Loss Bounds for Universal Sequence Prediction](https://www.hutter1.net/ai/ploss.pdf), and in the [Universal Artificial Intelligence](http://www.hutter1.net/ai/uaibook.htm) book page.

Two limits are part of the theorem, not footnotes.

- The procedure quantifies over all programs. It is not computable. Any program that tries to run it has to approximate.
- The bound depends on the choice of universal machine. The additive constant can be enormous. A finite bound that is larger than any corpus one will ever see does not yield a practical guarantee. The theorem says the total extra loss stays finite for a computable source. It does not say the loss is small at the prefix one actually has.

Kolmogorov complexity `K(x)` is the length of the shortest program that prints `x` and stops. It is not computable. It is upper semicomputable: one can search and find shorter programs over time, and one cannot in general know that the current champion is the shortest. [Kolmogorov complexity](https://en.wikipedia.org/wiki/Kolmogorov_complexity), Wikipedia. [Solomonoff's theory of inductive inference](https://en.wikipedia.org/wiki/Solomonoff%27s_theory_of_inductive_inference), Wikipedia.

## What the computable approximations actually search

**Levin search.** Leonid Levin's universal search dovetails all programs, giving each program a slice of time proportional to `2` to the minus its length, and it runs until one of them meets the specification. It solves any problem with a verifiable solution in time that is optimal up to a large multiplicative constant. Marcus Hutter, [The Fastest and Shortest Algorithm for All Well-Defined Problems](https://arxiv.org/abs/cs/0206022), 2002, is an accessible exposition of that claim and of the constant. The constant is the reason this is not a training algorithm for text.

**Minimum description length.** MDL turns the same idea into a model-selection rule: prefer the model that minimizes the bits of the model plus the bits of the data given the model. Peter Grünwald, [A tutorial introduction to the minimum description length principle](https://arxiv.org/abs/math/0406077), 2004. A hand-written rule table is an MDL hypothesis when the table is the model. MDL does not generate the table.

**Compression-based prediction.** Arithmetic coding turns a next-symbol distribution into a compressor, and a compressor defines a next-symbol distribution. Matt Mahoney's [PAQ](http://mattmahoney.net/dc/paq.html) family and Byron Knoll's [cmix](https://www.byronknoll.com/cmix.html) ([source](https://github.com/byronknoll/cmix)) are practical compressors in that line. They are strong on compression ratio and expensive in time. They are mixtures of context models and related predictors. They are not a search over all programs, and the model they learn is not an auditable symbolic derivation.

**A Monte Carlo AIXI approximation.** Joel Veness, Kee Siong Ng, Marcus Hutter, William Uther, and David Silver, [A Monte Carlo AIXI Approximation](https://arxiv.org/abs/0909.0801), 2009. The agent called MC-AIXI-CTW uses context-tree weighting as its environment model and Monte Carlo tree search for actions. Context-tree weighting is a mixture of variable-order Markov models with a bounded depth. It is a computable predictor with a real regret story inside that class. It is not Solomonoff induction.

Each of these is a restriction of the universal search. The restriction is the model. Once the restriction is fixed, "more powerful than a transformer" is an empirical question about two restricted classes, not a corollary of Solomonoff's theorem.

## Language modeling is compression

Claude Shannon, [A Mathematical Theory of Communication](https://people.math.harvard.edu/~ctm/home/text/others/shannon/entropy/entropy.pdf), 1948, identifies the entropy of a source with the expected length of the best code. A next-token model that assigns probability `p` to the token that occurs pays `-log p` nats. Summed over a corpus, that is the ideal code length of the corpus under the model.

Grégoire Delétang, Anian Ruoss, Paul-Ambroise Duquenne, Elliot Catt, Tim Genewein, Christopher Mattern, Jordi Grau-Moya, Li Kevin Wenliang, Matthew Aitchison, Laurent Orseau, Marcus Hutter, and Joel Veness, [Language Modeling Is Compression](https://arxiv.org/abs/2309.10668), show the practical face of that identity: a language model is a compressor, and off-the-shelf models compress text competitively with purpose-built compressors. A transformer is already an approximate compressor.

Ashish Vaswani, Noam Shazeer, Niki Parmar, Jakob Uszkoreit, Llion Jones, Aidan N. Gomez, Łukasz Kaiser, and Illia Polosukhin, [Attention Is All You Need](https://arxiv.org/abs/1706.03762), 2017, define the architecture used for the large models in that comparison. The loss those models train is the log loss above. Matching Solomonoff's objective means matching this loss. It does not mean searching Solomonoff's hypothesis class. The transformer searches a parametric family whose size is the number of weights. That family is large and useful. It is computable. It is not the set of all programs.

## The pure-symbolic core

The comparison target is the public core of [arccoxx/pure-symbolic-lm](https://github.com/arccoxx/pure-symbolic-lm) at commit [`755b9d3`](https://github.com/arccoxx/pure-symbolic-lm/tree/755b9d31702b5d6002cdbe4bc9ba225908145736) on 8 December 2026. The [README there](https://github.com/arccoxx/pure-symbolic-lm/blob/755b9d31702b5d6002cdbe4bc9ba225908145736/README.md) states the contract:

- The core has no learned parameters. Letters, phoneme rules, morphology, a phrasebook, definitions, short descriptions, and a ConceptNet-style graph are explicit data.
- The same input produces the same canonical JSON.
- Every answer carries the rule, entry, or edge that fired.
- If nothing fires, the output is the string `unknown`.

That is an abstention contract. A Solomonoff predictor does not abstain. It bets on the shortest programs that still agree with the prefix, and it always has a next-bit distribution. A transformer does not abstain either, unless a separate rule is added on top of the probabilities. The symbolic core's failure mode is a recorded miss. The other two failure modes are a confident continuation.

The core's letter-to-sound table is a finite set of regular-context rules (the NRL rules of Elovitz et al., as the other repository describes them). The scan is deterministic and left to right. Some patterns use a starred class, so the look-ahead is not a fixed window, but there is still no stack and no learned weight. It is the same family of hand-written symbolic map as the transcriptor's regular tier. It is not a Kolmogorov search.

## Where each one wins

|  | Solomonoff and its approximations | pure-symbolic-lm core | transformer |
| --- | --- | --- | --- |
| Hypothesis class | All computable sources, or a chosen restriction (CTW, a PAQ mixer, a two-part code) | The rules and tables that were written | A fixed parametric family |
| Objective | Log loss / prediction error, optimal in the limit for the unrestricted case | None. A rule fires or the answer is `unknown` | Log loss on tokens, minimized in training |
| Computable | The unrestricted predictor is not. Levin search, MDL, PAQ, cmix, and MC-AIXI-CTW are | Yes | Yes, after training |
| Parameters | None in the ideal. The approximations store a mixture or a context model | Zero learned parameters | The weight vector |
| When it is right | In the limit, on a computable source, up to a huge constant. A good compressor is right when the source matches its context model | When a written rule applies. The trace names the rule | When the training distribution covers the pattern. Fluency and breadth come from data and scale |
| When it fails | The ideal does not finish. The approximations miss what their restricted class cannot represent, and they do not hand back a proof | Anything not in the tables. The honest output is `unknown`, which is a failure to answer, and it is a visible one | No abstention by default. The continuation can be fluent and unsupported. The weights are not a derivation |
| Audit | The ideal is one shortest program, which one cannot reliably identify. PAQ and cmix are inspectable as code and opaque as explanations | Every step has an id | A probe can look at activations. The weights are not a rule trace |
| Cost | Levin search and cmix spend time for ratio. The Solomonoff constant dominates the ideal | A table lookup | Training is heavy. Inference of a trained model is the practical default for open-ended text |

The symbolic core wins on the rows it was built for: a covered rule, a stable JSON result, a name for the step that fired, and silence otherwise. It loses as soon as the question is outside the tables. It will not discover a shorter program for an unseen pattern.

A transformer wins on coverage, fluency, and in-context pattern match across text it was trained to compress. It loses on audit and on abstention. Its compression is real, as Delétang et al. measure, and it is compression by a particular architecture.

Solomonoff induction wins as a theorem: no other predictor has a much better total loss on every computable source. Levin search wins the same kind of theorem for verifiable problems, up to a multiplicative constant that keeps it off the critical path. PAQ and cmix win compression contests inside their model class and lose on speed and on explanation. MC-AIXI-CTW wins a clean approximate-AIXI experiment inside context-tree weighting. None of these is a strictly stronger drop-in replacement for a transformer. Each is a different class, with a different bill.

## What this does not say about the transcriptor

Running the transcriptor on raw bits, or asking a Diophantine equation to name the next bit, does not instantiate Solomonoff induction. A finite transducer on bits is a rational relation on `{0,1}`. An unrestricted Diophantine definition can name any recursively enumerable relation, including relations no program can decide. Neither object is the Solomonoff mixture.

A later design can still use compression as a test. A proposed regular map is a program. Its length plus the length of the data it fails to represent is an MDL score against another map. That is a way to compare two circuits once they exist. It is not a reason to replace the regular core with a search over all polynomials. The architecture note keeps that search bounded on purpose.
