# Hilbert’s sixteenth problem — nonalgebraic limit cycles in Liouvillian systems

**[Full proof (PDF, 50 pages)](hilbert-16/Liouvillian_Limit_Cycles.pdf)** · [Full proof (Markdown)](hilbert-16/Liouvillian_Limit_Cycles.md)

*Planar limit cycles, hyperbolic returns and Liouvillian polynomial fields* · 21 December 2026

**PACE-assisted result.** The maximum number of nonalgebraic limit cycles grows quadratically with the degree. If a Liouvillian field of degree at most $d$ has even one nonalgebraic limit cycle, the sum of return multiplicities over all its limit cycles is at most $3d^2-2$.

## What is counted?

A limit cycle is an isolated periodic orbit of a real planar polynomial field. Count each geometric image once. Write $H(d)$ for the supremum of this count over all fields of degree at most $d$.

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

Together with uniform finiteness and the superquadratic lower bound for $H(d)$, this shows that each maximum is asymptotic to half of $H(d)$. Proposition 1.6 gives the argument and references.

## Where to find the proofs

| Result | Manuscript | PDF page |
|---|---|---:|
| Attracting and repelling hyperbolic cycles | Proposition 1.6 | 6 |
| Nonalgebraic cycles and the total return multiplicity bound | Theorem 2.1 | 8 |
| Quadratic growth and convergence of the normalized maxima | Theorem 4.1 | 15 |
| Exact maximum for polynomial pullbacks of a fixed field | Theorem 4.5 | 19 |
| Bounds for large covering orders | Theorem 7.2 and Corollary 8.2 | 34, 46 |
| Zeros of polynomial expressions in first returns and their derivatives | Theorem 9.1 | 47 |

Sections 1–8 establish the degree estimates independently of the first-return zero count in Section 9. Section 9 uses OpenAI’s analytic passage estimates.

[All results](README.md) · [PACE](../../README.md#featured-achievements)
