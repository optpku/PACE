# Hilbert’s sixteenth problem — nonalgebraic limit cycles in Liouvillian systems

[Results](README.md) · [PACE](../../README.md#featured-achievements)

**Area.** Planar polynomial dynamics and Liouvillian integrability.

**Result.** For Liouvillian polynomial fields, the maximum number of nonalgebraic limit cycles grows quadratically with the degree. If a field in this class has even one nonalgebraic cycle, the PACE-assisted manuscript bounds the sum of return multiplicities of all its cycles.

## What is counted?

The second part of Hilbert’s sixteenth problem asks about the number and arrangement of limit cycles of real planar polynomial fields. A limit cycle is an isolated periodic orbit. Count each geometric image once. Write $H(d)$ for the supremum of this count over all fields of degree at most $d$.

For the restricted count $A(d)$, take $d\ge 1$ and impose two conditions.

1. The field $V=(Q,P)$ is Liouvillian integrable. In Singer’s formulation, for $\omega=Q\,dy-P\,dx$ there is a rational one-form $\lambda$ with $d\lambda=0$ and $d\omega=\lambda\wedge\omega$. The degree of $\lambda$ is unrestricted.
2. Count only cycles that lie on no algebraic curve. Then take the maximum over these fields.

The manuscript gives the following bounds and limit.

$$
\left\lfloor\frac{d+1}{4}\right\rfloor^2
\le A(d)\le\frac{5d^2-d-2}{2},
\qquad
\lim_{d\to\infty}\frac{A(d)}{d^2}
=\sup_{j\ge 1}\frac{A(j)}{(j+1)^2}\in[1/16,5/2].
$$

Every cycle in this count is hyperbolic, meaning its first-return derivative differs from one. The exact value of the limiting coefficient remains unknown.

## When does the bound extend to all cycles?

For a cycle $C$, let $m_C$ be the order of the zero of the return displacement $R(s)-s$ at the corresponding fixed point. A hyperbolic cycle has $m_C=1$.

If a nonzero algebraic multiple of $\omega$ is closed on a finite algebraic cover, all limit cycles are algebraic. Outside this case the manuscript obtains

$$
L_{\mathrm{alg}}\le\frac{(d+2)(d-1)}{2},
\qquad L\le\sum_C m_C\le 3d^2-2,
$$

where $L_{\mathrm{alg}}$ counts algebraic cycles and $L$ counts all cycles. A single nonalgebraic cycle rules out the finite-cover case, so the second inequality then controls every cycle of that field.

There is a separate estimate for large covering orders. In the finite-cover case, take the least positive integer $N$ for which one can choose $\lambda=N^{-1}d\log R$ with $R$ rational. When $N$ exceeds the manuscript’s degree-dependent threshold $N_*(d)$, every cycle has order at least two and $2L\le\sum_C m_C\le 6(d-1)(d+2)$.

## How the bounds for nonalgebraic cycles arise

- **Upper bound.** A finite selection of nonalgebraic cycles splits into at most $d(2d-1)$ groups. Each nonsingleton group has a common transversal with a complete return interval. Between successive members of the same group, the multiplier calculation forces a hyperbolic algebraic cycle. Intersections with real fibers of a rational map bound the number and multiplicities of these intervening cycles.
- **Lower bound and limit.** Start with the cubic example of Benterki and Llibre. The Chebyshev pullback of Eshkobilov, Kadyrov and Mamayusupov yields $m^2$ copies of its nonalgebraic cycle in degree $4m-1$. Replicating a degree-$j$ example gives $A((j+1)m-1)\ge m^2 A(j)$. Taking $m=\lfloor(d+1)/(j+1)\rfloor$ for fixed $j$ gives the lower limit in the formula above. The supremum in that formula bounds the upper limit.

## Relation to the unrestricted problem

For all real polynomial fields, let $H_-(d)$ and $H_+(d)$ be the largest numbers of attracting and repelling hyperbolic cycles, respectively. The same grouping argument and two opposite rotations of the field give

$$
H(d)\le 2H_-(d)=2H_+(d)\le H(d)+d(2d-1).
$$

Thus each maximum is asymptotic to half of $H(d)$, using uniform finiteness and any lower bound growing faster than $d^2$. The [sextic lower bound for the unrestricted count](https://palomar-registry.org/entry?id=PALOMAR-2026-12-19-000139&version=1) illustrates the difference in growth between the unrestricted and Liouvillian counts.

## Sources

- *Planar limit cycles, hyperbolic returns and Liouvillian polynomial fields*. PACE-assisted research manuscript, 21 December 2026. Propositions 1.5–1.6, Theorems 2.1, 4.1 and 7.2, and Corollary 8.2. This page summarizes the natural-language arguments. The external formalizations below concern the unrestricted problem.
- M. F. Singer. [Liouvillian first integrals of differential equations](https://singer.math.ncsu.edu/papers/liouvillian_first_int.pdf). Theorem 1 and its corollary.
- G. Cousin, A. Lins Neto and J. V. Pereira. [Toward Effective Liouvillian Integration](https://arxiv.org/abs/1604.05276), Theorem 2.2 and Lemma 4.3.
- R. Benterki and J. Llibre. [The cubic example used for replication](https://ejde.math.txstate.edu/Volumes/2012/78/benterki.pdf).
- O. Eshkobilov, S. Kadyrov and K. Mamayusupov. [Limit-Cycle Replication via Chebyshev Pullbacks and a Quadratic Ceiling for Separable Schemes](https://arxiv.org/abs/2604.12883), Theorem 1.
- OpenAI. [Uniform bounds for planar polynomial limit cycles](https://github.com/openai/math/tree/main/preprints/uniform-bounds-for-planar-polynomial-limit-cycles-September-24-2026). Theorem 1.1, 24 September 2026.
- A. Gerko. Palomar records for [uniform finiteness](https://palomar-registry.org/entry?id=PALOMAR-2026-12-18-000066&version=1) and [the sextic lower bound](https://palomar-registry.org/entry?id=PALOMAR-2026-12-19-000139&version=1), December 2026.
