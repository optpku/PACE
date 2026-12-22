# Planar limit cycles, hyperbolic returns and Liouvillian polynomial fields

**Counting statements.** For a real planar polynomial field of degree at most
$d\ge1$, write $L$ for the number of isolated periodic images and
$m_C$ for the zero order of the return minus the identity at $C$.
Subscripts $\mathrm{alg}$ and $\mathrm{tr}$ count algebraic and
nonalgebraic images, respectively. Any finite selection of limit cycles splits into at most $d(2d-1)$
singletons or groups with a complete return interval. On each
interval the signs of the logarithmic multipliers alternate when
all cycles on the interval are hyperbolic. The maximum number
of hyperbolic attractors is asymptotic to half the unrestricted
maximum, as is the maximum number of hyperbolic repellers
(Proposition 1.6). At any maximum, the even-order cycles pair
by their first variations (Proposition 1.7).

For Liouvillian fields the nonalgebraic limit cycles are hyperbolic.
Outside the finite-cover case the estimates are
$$
 \begin{aligned}
 L_{\rm tr}&\le (5d^2-d-2)/2,\qquad
 L_{\rm alg}\le(d+2)(d-1)/2,\\
 L&\le\sum_Cm_C\le3d^2-2 .
 \end{aligned}
$$
The nonalgebraic bound holds in the entire Liouvillian class since
the finite-cover case has only algebraic cycles. The maxima of the
nonalgebraic count in the full class and of the total count, the
hyperbolic count and the sum of return orders outside the finite-cover
case have positive finite limits after division by $d^2$.

Sections 1–4 prove these estimates and the exact count for polynomial
pullbacks. Sections 5–8 treat cyclic covers. In particular, above
the explicit threshold $N_*(d)$ for the least covering order, every
cycle has order at least two and their orders sum to at most
$6(d-1)(d+2)$. Section 9 uses the analytic passage estimates of
OpenAI to count distinct zeros of expressions in first returns
and their derivatives. The preceding degree estimates do not use
that count.

## 1. Complete return intervals between selected cycles

A limit cycle is the image of a nonconstant periodic solution with an
open neighborhood containing no other whole periodic image of the same
field. Count each image once.

**Theorem 1.1 (annuli for a finite selection).** For a real polynomial
field $V=(Q,P)$ of degree at most $d\ge1$ put
$$
 p_0=d(2d-1),\qquad G=p_0,\qquad M=d(p_0+d+1).
$$
Any finite selection of its limit cycles splits into at most $G$ groups.
Each group is a singleton or has the following properties.

* Its innermost and outermost cycles bound a closed annulus free of equilibria.
  The annulus is cut by at most $M$ transverse arcs joining its boundaries.
* On any one of these arcs the whole closed section interval has an increasing
  analytic first return onto itself. The two endpoints are fixed. Every
  selected member of the group gives a distinct isolated fixed point, including
  in the relative topology at the endpoints.
* All trajectories from the interval follow the same cyclic sequence of
  passages up to the return. The passage maps extend locally at the endpoints.
  The flight times need no common upper bound over the fields.

**Proof.** Uniqueness excludes equilibria on a nonconstant periodic
trajectory. Its period group is closed and has no small nonzero element
by local monotonicity in a coordinate. The least turn therefore traces
a regular Jordan curve. Two different images are disjoint. Neither
coordinate can be constant on such a curve.

Suppose the selection is nonempty. Use a rotation depending
on this finite selection. On each analytic periodic parametrization
$\gamma(t)$, $\det(\dot\gamma,\ddot\gamma)$ has only finitely many
zeros on a least turn. Otherwise the unit tangent would be constant,
since its derivative vanishes identically, which precludes closure.
Choose the first coordinate $x$ so that its differential annihilates
none of the finitely many tangent directions at these zeros. At every
zero of $\dot x$ on a selected cycle we now have $\ddot x\ne0$.
Write $V=(Q,P)$ in the rotated coordinates. Rotation preserves degrees,
divergence and the oriented area form.

The cut $Q=0$ meets each selected cycle at the extrema of $x$.
Write its reduced equation as $JIF=0$, with $J$ the product of
factors depending only on $x$ and $I$ the product of all other
invariant factors, those satisfying $f\mid Vf$. Put $D=IF$.
Call the connected components of $JI=0$ obstacles. These sets
are invariant by the scalar equation for each factor along a
trajectory, including the vertical lines since $J$ divides $Q$.
At a selected hit,
$$
           0\ne VQ=P Q_y .
$$
Thus the hit is on exactly one simple factor, is transverse to it and
has $D_y\ne0$. It misses every invariant factor. In particular $D,F$
are nonconstant. Mark only
$$
        \{D=D_y=0\}\ \cup\ \{D=J=0\}\ \cup\ \{F=P=0\}.
$$
Here $D,D_y$ are coprime because every factor of $D$ depends on $y$.
Also $F,P$ are coprime, since a common factor of $Q,P$ is invariant.
Writing $l=\deg D$, Bézout bounds the number of marks by
$$
          l(l-1)+l(d-l)+ld=l(2d-1)\le p_0 .
$$
The selection misses all marks. Every equilibrium lies on an obstacle
or at a mark. At an unmarked point of $F=0$ off the obstacles we have
$P F_y\ne0$, so transversality holds. A compact obstacle cannot meet
a vertical line component, and an $x$ extremum on it gives $D_y=0$.

Off marks and obstacles the cut consists of transverse arcs.
On each oriented arc $D_y\ne0$ makes the tangential derivative
of $x$ strictly of one sign, so the arc is a graph. Temporarily remove the
vertical lines through marks and the at most $d$ lines over zeros
of the leading coefficient of $D$ in $y$. In each open strip the
simple ordered roots extend throughout by the implicit function
theorem and local boundedness of roots. Each arc contains at least
one such graph, giving at most $M$ arcs. A bounded end has a unique
limit because its connected cluster set lies among the finitely
many roots on the limiting vertical line. No vertical line is a
factor of $D$. At the limit the implicit function theorem extends
the arc unless it meets a mark or obstacle.

Each arc meets a given periodic image at most once. Along the arc the
crossing determinant with $V$ is nonzero with constant sign. Two successive
crossings of a Jordan boundary would alternate between entering and
leaving, since $V$ orients the whole boundary. This would give opposite
signs. Between any two proposed crossings there are only finitely many
on that compact subarc by transversality.

Every selected cycle has a mark or obstacle in its interior. Indeed,
follow a transverse cut from a hit into the bounded Jordan interior.
It cannot meet the same boundary again. Hence its end is finite, belongs
to the removed set and lies strictly inside since the cycle avoids the
removed set.

An obstacle in that interior is compact and brings a marked point with
it. Record just the nonempty subset of the at most $p_0$ marked points
inside each selected cycle. Two cycles with equal records enclose a
common point and are nested, since they are disjoint. Distinct records
are nested or disjoint. Order the distinct records by inclusion and
choose one representative cycle for each. For a record $S$, let
$S_1,\ldots,S_h$ be its maximal proper subrecords in this family.
Their closed Jordan disks are disjoint in the interior of the
representative of $S$.

We claim that $S\setminus\bigcup_i S_i$ contains a mark. For $h=0$
this is nonemptiness, and for $h=1$ it follows from strict inclusion.
For $h\ge2$ take the closed region between the outer curve and those
$h$ inner curves. If there were no equilibrium there, the map
$V/|V|$ to the circle would have total boundary degree zero, since
the oriented boundary is null homologous in the region. Its degree
on each curve traversed counterclockwise is one by the turning
number theorem for a regular Jordan curve. The normalized field
is either the oriented unit tangent or its negative all along that
curve. With the boundary orientations the total is therefore $1-h$,
a contradiction. An equilibrium in the region is marked or lies
on an obstacle confined to the region, since no boundary meets an
obstacle. That obstacle is compact and contains a mark. This proves
the claim without requiring isolated equilibria.

The remaining subsets for distinct records are pairwise disjoint.
Choosing one mark from each gives at most $G=p_0$ groups.

For a nonsingleton group take the closed annulus $A_0$ between its
extreme members. It contains no marked point. An obstacle meeting
$A_0$ would lie wholly in its interior by connectedness and avoidance
of both boundaries. This would be a compact obstacle without a marked
point. In particular the annulus contains no equilibrium.

Every arc portion in $A_0$ joins its two different boundaries.
The arc has no end there, cannot run to infinity there and cannot
return to the same boundary. These portions are disjoint crosscuts.
Each cycle of the group meets each crosscut exactly once by separation
and the same alternation argument. At least two crosscuts lie on
$Q=0$, since the minimum and maximum of $x$ give distinct hits.

Cutting the annulus along one crosscut gives a disk. The other disjoint
crosscuts successively split it into disks, each bounded by consecutive
cuts and two periodic sides. The sign of $Q$ is strict and fixed in
each open disk. Following one periodic side shows which cut is incoming
and which is outgoing. Transversality extends these directions along
the cuts. A trajectory entering the open disk cannot cross a periodic
side. If it failed to exit, it would exist for all positive time by
compactness and its monotone $x$ coordinate would tend to a limit $x_*$
between the extreme abscissae of the outer cycle.

The polynomial $Q(x_*,y)$ is not identically zero. Otherwise the vertical
line $x=x_*$ would be invariant and would meet the outer cycle by the
intermediate value theorem, which is impossible. Every accumulation
point as time tends to infinity lies on this vertical line and has
$Q=0$. Indeed any fixed short forward flight from such a point is a
limit of late flights, so has constant abscissa $x_*$. The accumulation
set is connected as the intersection of nested compact connected
closures of tails. It is contained in a finite set by the nonzero
polynomial just identified. Thus the trajectory converges to a single
point, necessarily stationary by continuity of the flow, a contradiction.

The same reasoning in backward time gives a bijection onto the entire
next cut. On the two periodic sides the corresponding flights are finite
as well. At each start the finite flight and the transverse arrival give
an analytic hitting map locally, with analytic inverse by reversed time.
To see that this branch is the next hit, use the transverse collars at
both ends and compact separation from the cuts on the remaining closed
middle segment. This also works at the two periodic sides, keeping the
branch on the annulus side of the endpoint.

Composition around the annulus gives a first return $R$ fixing the
endpoints. It is an increasing analytic diffeomorphism with $R'>0$.
Nearby fixed points reconstruct nearby whole periodic images by continuity
during these finitely many flights. A different point on the section cannot
represent the same periodic image by the one-hit property. Hence the fixed
point of a selected limit cycle is isolated. $\square$

### 1.1. Multipliers on a complete interval

For a periodic image $C$ write $M_C$ for its return derivative.
It is unchanged by a change of transverse coordinate. If $z(t)$
traces a least turn of duration $T_C$, then
$$
 M_C=\exp I_C,\qquad
 I_C=\int_0^{T_C}\operatorname{div}V(z(t))\,dt .
$$
Indeed, take the determinant of the differentiated hitting equation
with the terminal velocity. The term from differentiating the time
drops out, the flow derivative transports the initial velocity to the
terminal one, and the transverse determinants cancel at a fixed point.
The determinant of the flow derivative solves the scalar variational
equation with coefficient $\operatorname{div}V$ and initial value one.
A cycle is hyperbolic exactly when $I_C\ne0$. For $M_C<1$ it
attracts from both sides and for $M_C>1$ it repels from both sides,
by contraction of the return or its inverse.

On a nonsingleton interval of Theorem 1.1 include **all** intervening
fixed points. They are finite in number by analyticity across the
endpoints and isolation at one of them. Every one is isolated as a
periodic image. A periodic trajectory sufficiently close to an interior
one meets the cut by continuous dependence for a turn. Its successive
hits are a finite orbit of the increasing return, hence fixed points.
The endpoints were selected limit cycles. If all these fixed points
are simple, the signs of $R'-1$ alternate, since $R-s$ has constant
strict sign on each intervening gap. Thus attracting and repelling
cycles alternate, including the endpoints.

**Corollary 1.2.** If the integral $I_C$ has the same strict sign on
every periodic image of the field, there are at most $G$ limit cycles.

**Proof.** A nonsingleton interval would contain two consecutive
simple zeros crossing in the same direction. Arbitrary finite
selections now give the claim. $\square$

### 1.2. A sign condition on the regular set

**Proposition 1.3.** Suppose a $C^1$ one-form $\lambda$ on $\{V\ne0\}$
satisfies $\lambda(V)=\operatorname{div}V$ and
$d\lambda=A\,dx\wedge dy$, with $A$ of one weak sign on each
connected component. Then $L(V)\le 2G$. If $A=0$, all limit cycles
are hyperbolic and $L(V)\le G$. In either class the maximum number
of hyperbolic nonalgebraic cycles is at least
$\lfloor(d+1)/4\rfloor^2$, as proved in Section 4.4.

**Proof.** For a complete interval take a transverse parametrization
$\sigma(s)$ and let $T(s)$ be the return time. Put
$H(t,s)=\phi_V^{tT(s)}(\sigma(s))$ for $0\le t\le1$. Write
$\omega=Q\,dy-P\,dx$, $H^*\omega=w\,ds$ and
$H^*\lambda=p\,dt+q\,ds$. At a fixed $s$ the equation
$d\omega=\lambda\wedge\omega$ gives $w_t=pw$. Thus $w$ has one
strict sign on the strip. Also $q_t-p_s=T(s)A(H)w$, so
$$
 \partial_t(w_s/w-q)=-T(s)A(H)w.
$$
Write $\ell(s)=(w_s/w-q)(0,s)$. At the top both $w$ and $q$
are their bottom values at $R(s)$ times $R'(s)$. Integration gives
$$
 \frac{R''}{R'}+\ell(R)R'-\ell(s)
       =-\int_0^1 T(s)A(H)w\,dt .
$$
For $u'(s)=\exp(\int_{s_0}^s\ell(v)\,dv)$ the left side is the
$s$-derivative of the logarithm of the derivative of
$u\circ R\circ u^{-1}$ at $u(s)$. The displacement in $u$ is
convex or concave. Three zeros would force equality with the chord
on the entire segment between the extreme zeros, excluding isolation.
Thus each group contributes at most two cycles.

For $d\lambda=0$ the return in this coordinate is affine, so fixing
two endpoints forces the identity. The calculation also applies on
a short section through a single periodic orbit, with $u$ defined
on an interval containing both the source and image. An affine map
fixing a point with derivative one is the identity. This excludes a
neutral isolated cycle and proves the stronger bound. $\square$

### 1.3. Common cuts and regular endpoint equations

**Proposition 1.4.** Put $n=2\binom{d+2}{2}$. For a coefficient
vector $\beta=(q,p)\in\mathbb R^n$ of two polynomials in $x,y$
of degree at most $d$, write $E(\beta)=y(1)$ when
$$
 y'=p(x,y)/q(x,y),\qquad y(0)=0,\qquad q(x,y(x))>0
                         \quad(0\le x\le1)
$$
has a finite solution throughout. This is an analytic function on
an open domain by compactness and analytic ODE dependence.
Write $E_r$ for $r$ separate calls of $E$.

For fixed $d$ there is a finite list of rational matrices $B$ of sizes
$rn\times r$ such that any finite selection of hyperbolic periodic
images can be assigned to the list and injected at each entry into
the regular roots
$$
 u=E_r(v+Bu),\qquad \det(I-DE_r(v+Bu)B)\ne0.                 \tag{1.1}
$$
Each entry uses one translation $v$ for the whole selection. In
particular, after placing the images in $(-1,1)^2$ and normalizing
the largest absolute coefficient to one, the number of selected
images with least period at most $T$ in that normalization is
bounded in terms of $d,T$.

**Proof.** Use a common translation and positive dilation, then
a constant time rescaling, as in the statement. On each orbit
$Q^2/(Q^2+P^2)$ assumes both zero and one at coordinate extrema.
Choose one regular value $\theta\in(1/3,2/3)$ for all its
restrictions in the selection. Only finitely many critical values
occur by analyticity. Cut at all hits of
$$
             q_\theta=(1-\theta)Q^2-\theta P^2=0 .
$$
The subset where $Vq_\theta\ne0$ decomposes uniformly in the
coefficients and $\theta$ into boundedly many points and regular
arcs by semialgebraic cell decomposition. The entry and exit
argument of Theorem 1.1 gives at most one hit per arc. Between
successive cuts the sign selects a nonzero velocity component
even at the ends. Signed coordinate permutations $S_i$ give
increasing horizontal coordinate and slope of modulus at most
$\sqrt2$. There are finitely many possible lists of these choices.

For successive vertices $z_i$ in cyclic order put
$$
 \begin{aligned}
 (s_i,t_i)&=S_i(z_{i+1}-z_i),\qquad s_i>0,\\
 (Q_i,P_i)(x,y)&=S_i V\big(z_i+S_i^{-1}(s_i x,y)\big).
 \end{aligned}
$$
The square system in the vertices has rows
$$
       q_\theta(z_i)=0,\qquad E(Q_i,s_iP_i)-t_i=0 .          \tag{1.2}
$$
The first rows leave just tangent variations to the cuts. With
$z_i$ fixed, the derivative of the second row in the signed arrival
coordinates is $(P_i(1,t_i)/Q_i(1,t_i),-1)$, since varying the span
reads the same graph at a different abscissa. It is nonzero on the
arrival cut tangent. Elimination transports each transverse variation
to the next by the actual passage derivative. The last equation on
the first variation is multiplication by $M_C-1$, so the root is
regular exactly for a hyperbolic image.

To obtain (1.1), keep the vertex coordinates as slots. All operations
in (1.2) outside the endpoint calls are polynomials with rational
coefficients in these slots, $\theta$ and the field coefficients.
The value $a$ is read by $E(1,a)$. To multiply two available
values $a,b$, use an integer $M>4|b|$ and the identity
$$
 E(1+2bx/M,\ a+4by/M)=a+ab/M .
$$
Indeed the solution is $ax+abx^2/M$. The normalized boxes give
bounds on all intermediate polynomial values at witnesses, including
the physical outputs $t_i$. Fix the integers once for each pattern.
Every added denominator is then greater than $1/2$ there.
All inputs are now affine in earlier outputs and the vertex slots,
with fixed rational linear parts. Only the constant terms depend
on the common data. For each vertex slot $u_\nu$ use the equation
$u_\nu=E(1,u_\nu+f_\nu)$, with $f_\nu$ the corresponding computed
residual of (1.2). Eliminating the triangular computation rows leaves
the negative of the Jacobian of (1.2). The marked vertex distinguishes
different images, proving the injection.

For the bounded-period assertion one can count directly on one
transverse cut. On a fixed larger square the normalized fields and
their first derivatives are uniformly bounded also on a complex
neighborhood. Picard iteration gives a common short time $\delta>0$
with analytic flow on a neighborhood of the compact data box.
For example, on paths within distance one of the initial point,
take $\delta$ times both bounds less than $1/2$ on a slightly
larger box. Divide $t\le T$ into a fixed number of equal times
less than $\delta$ and keep the intermediate positions in the
open square. The equations
$$
 q_\theta(z)=0,\qquad \phi_V^t(z)=z,\qquad 0<t\le T
$$
now define a globally subanalytic family using these compositions
of restricted analytic functions. At a selected least turn the
time column is $V(z)$ and the transverse equation has derivative
$M_C-1$ in the cut coordinate. Each mark is an isolated solution.
Uniform finiteness of components of globally subanalytic fibers
bounds their number. This argument places no lower bound on
$|M_C-1|$. $\square$

### 1.4. Realizing a count by hyperbolic images

**Proposition 1.5.** For any nonempty open square $D$, the supremum
of the number of limit cycles in the plane over all fields of degree
at most $d$ equals the supremum of the number of hyperbolic periodic
images contained in $D$ over the same fields.

**Proof.** Put any finite selection of $h$ cycles in $D$ by one
translation and dilation. Choose disjoint open tubes in $D$ and
write $J(x,y)=(-y,x)$. Rotate the field by the common perturbation
$V_\mu=V+\mu JV$. At a marked point $z_0$ put $v=V(z_0)$ and use
the section $z_0+sJv$. Near the least turn of time $T$ the first
return $R(s,\mu)$ is analytic. A short flow box excludes immediate
rehits, the compact middle of the turn misses a sufficiently short
section, and the final hit is transverse. The whole nearby turn
stays in its tube.

Let $B(t)$ transport variations from time $t$ to $T$ on the original
orbit $z(t)$. Then $B(t)V(z(t))=v$ and $\det B(t)>0$. Taking the
determinant with $v$ removes the hitting-time variation. Variation
of constants gives
$$
 R_\mu(0,0)=\frac{1}{|v|^2}\int_0^T
           \det B(t)\,|V(z(t))|^2\,dt>0 .
$$
The fixed points are thus $\mu=k(s)$, with an isolated analytic
zero at $s=0$. On each sufficiently short punctured half-interval,
$k'$ has a fixed nonzero sign. That half contributes one solution
at one of the levels $\pm\epsilon$ for every sufficiently small
$\epsilon>0$. There $R_s-1=-R_\mu k'\ne0$. Distinct hits represent
different images since each nearby turn closes at its first hit.
Take one $\epsilon$ small enough for the entire selection. Together
the two fields give at least $2h$ hyperbolic images, so one field
gives at least $h$. The reverse inequality follows from isolation of
a hyperbolic periodic image. Any nearby whole periodic image meets
the section by a flow box. Contraction in one time direction puts
the fixed point in the closure of that image and hence on it,
contradicting uniqueness. $\square$

This perturbation transfers the count over the full degree class.
All estimates below involving a particular integrating form are
proved for the original field.

**Proposition 1.6 (attraction and repulsion).** Let $A_V$ and $B_V$
count cycles attracting from both sides and repelling on both sides,
respectively, including degenerate ones. Whenever $L(V)$ is finite,
$$
 |A_V-B_V|\le G,\qquad G=d(2d-1).                            \tag{1.3}
$$
Write $H(d)$ for the supremum over all fields of degree at most $d$
of the total count, and $H_-(d),H_+(d)$ for the corresponding
suprema counting only attracting and only repelling **hyperbolic**
cycles. Then
$$
          H(d)\le 2H_-(d)=2H_+(d)\le H(d)+G .               \tag{1.4}
$$
Thus for $H(d)>0$ the proportion $H_-(d)/H(d)$ differs from
$1/2$ by at most $G/(2H(d))$. Finiteness follows directly from
OpenAI, Theorem 1.1 (reference in Section 9). The comparison
itself uses only finite selections.

**Proof.** On a complete interval the two-sided attracting zeros
of $R-s$ cross from positive to negative and the two-sided repelling
zeros cross in the reverse direction. Zeros of even order have
no sign change. Use the analytic extension at either endpoint to
include its exterior sign. The sign changes alternate, so the
difference in each group is at most one in absolute value. Taking
all cycles proves (1.3).

Reversing the field interchanges the two hyperbolic counts.
Proposition 1.5 gives the left inequality of (1.4). For a finite
selection of $a$ hyperbolic attractors, each gap between consecutive
selected members in one group contains a repelling cycle, possibly
degenerate. Distinct groups give disjoint gaps by their distinct
records. This produces at least $a-G$ additional cycles of that
same field, whence $2a\le H(d)+G$. Take the supremum.
$\square$

By the lower bound of order $d^2\log d$ for $H(d)$ of
[Han and Li, *Lower bounds for the Hilbert number of polynomial
systems*](https://doi.org/10.1016/j.jde.2011.11.024), (1.4) implies
$$
             \lim_{d\to\infty}\frac{H_-(d)}{H(d)}
             =\lim_{d\to\infty}\frac{H_+(d)}{H(d)}
             =\tfrac12 .
$$
In fact there are fields realizing both asymptotic proportions at
once. The hyperbolic supremum in Proposition 1.5 is a finite integer
by the same finiteness theorem, hence attained. The maximizing field has no further
limit cycles. Its attracting and repelling counts sum to $H(d)$
and differ by at most $G$ by (1.3). Dividing by $H(d)$ proves
the claim for any such sequence of maximizers.

**Proposition 1.7 (degenerate cycles at a maximum).** Let $\mathcal S$
be any selection of $h$ cycles of a field $V$ of degree at most $d$.
At each cycle use the section $z_0+sJv$ of Proposition 1.5, with
$v=V(z_0)$ and $J(x,y)=(-y,x)$. Write the displacement for $V+tU$ as
$$
 D_C(s,t;U)=a_Cs^{m_C}+O(s^{m_C+1})+
               t\big(L_C(U)+sK_C(U)+O(s^2)\big)+O(t^2).
$$
Here $a_C\ne0$ and $L_C,K_C$ are linear on the space of polynomial
perturbations of degree at most $d$. Put $\ell_C=L_C/L_C(JV)$.
For every $U$ with $\ell_C(U)\ne0$ on the selection,
$$
 H(d)\ \ge\ h+
 \left|\sum_{\substack{C\in\mathcal S\\m_C\ {\rm even}}}
          \operatorname{sgn}(a_C)\operatorname{sgn}(\ell_C(U))\right|.
                                                               \tag{1.5}
$$
In particular, if $V$ attains $H(d)$, its even-order cycles can
be paired so that the two members have identical $\ell_C$ and
opposite signs of $a_C$. If the functionals $\ell_C$ on the
even-order cycles are pairwise distinct, such a maximizer has no
even-order cycles. In this case every remaining cycle of order
greater than one satisfies $K_C|_{\ker L_C}=0$.

**Proof.** The sections are fixed as the field varies. Analytic
dependence gives the two linear forms. The same variation of
constants as in Proposition 1.5 gives
$$
 L_C(U)=|v|^{-2}\int_0^{T_C}\det B(\tau)\,
              \det(V(z(\tau)),U(z(\tau)))\,d\tau ,
$$
where $B(\tau)$ transports variations to the end of the turn.
In particular $L_C(JV)>0$ for every $C$. For $U$ as in (1.5)
solve $D_C=0$ as $t=k_C(s)$. The leading term is
$-a_Cs^{m_C}/L_C(U)$. For each small $t\ne0$ an odd order gives
one simple hit. An even order gives two if $tL_C(U)$ and $a_C$
have opposite signs and none if their signs agree. Use disjoint
tubes and choose the better of the two signs of $t$ to get (1.5).

At a maximum the signed sum vanishes for every such $U$.
For each distinct kernel among the even orders choose a point
on it off every other distinct kernel in the selection. Cross it
along $JV$. The functionals with that kernel are equal after
normalization, and each changes from negative to positive. Thus the
jump of the sum is twice the sum of the signs of $a_C$ in that
class. It is zero, giving the pairing.

Finally suppose all orders are odd and some $m_C\ge3$ admits
$L_C(U)=0$, $K_C(U)\ne0$. Add $uJV$ to $V+tU$ and solve the
equation at $s=0$ for $u=u(t)=O(t^2)$ by $L_C(JV)>0$.
The central zero is now simple with derivative $tK_C(U)+O(t^2)$.
Choose its sign opposite to $a_C$. At two fixed small endpoints
on either side of zero the original signs persist. There is
therefore another zero on each side. All these zeros are isolated
by analyticity and give distinct cycles in the tube. Every other
odd-order cycle persists at least once by the opposite endpoint
signs in its own tube. This exceeds $H(d)$, proving the last
assertion. $\square$

## 2. Real cycles of Liouvillian polynomial fields

Write $\omega=Q\,dy-P\,dx$ for a nonzero real field $V=(Q,P)$. We use the
rational criterion for Liouvillian integrability from
[Singer, Theorem 1 and its corollary](https://singer.math.ncsu.edu/papers/liouvillian_first_int.pdf#page=3).
There is a rational one-form $\lambda$ satisfying
$$
             d\lambda=0,\qquad d\omega=\lambda\wedge\omega .
             \tag{2.1}
$$
These are identities of rational forms. Poles at regular real points are
allowed, with no degree or multiplicity bound. We may take $\lambda$ real
by averaging it with its conjugate. In the terminology of transverse
affine structures, the foliation is **virtually transversely Euclidean**
if, in a finite algebraic extension of $\mathbb C(x,y)$, some nonzero
multiple of $\omega$ is closed. We call this the finite-cover case.
A periodic image is algebraic if it is contained in the zero set of a
nonzero polynomial. Real and complex polynomials give the same test.

**Theorem 2.1.** Let $d\ge1$ bound the degree of the field. Write $L$ for
its limit-cycle count and $L_{\rm tr}$ for the number of its nonalgebraic
limit cycles. For every field satisfying (2.1),
$$
                  L_{\rm tr}\le (5d^2-d-2)/2 .
                  \tag{2.2}
$$
All these cycles are hyperbolic. In the finite-cover case $L_{\rm tr}=0$.
Outside the finite-cover case, write $m_C$ for the order of vanishing
of a local first return minus the identity at an isolated cycle $C$,
and $L_{\rm alg}$ for the number of algebraic limit cycles. Then
$$
 \begin{aligned}
 L_{\rm alg}&\le (d+2)(d-1)/2,\\
 L&\le\sum_C m_C\le3d^2-2 .
 \end{aligned}                                      \tag{2.3}
$$
For each count $L_{\rm tr}$ in (2.2) and $L,\sum_C m_C$ in (2.3),
the maximum divided by $d^2$ has a positive finite limit, as shown
in Section 4.

In particular, as soon as a Liouvillian field has one nonalgebraic
limit cycle, the total order bound in (2.3) applies to **all** its
limit cycles. This follows immediately from the finite-cover assertion.

The global input from foliation theory in Sections 2 and 3 is the Riccati
classification in [Cousin, Lins Neto and Pereira, Theorem 2.2 and
Lemma 4.3](https://arxiv.org/pdf/1604.05276). We give the degree estimate
and the real counting argument. In particular the estimate will use
several real fibers when a cycle can have zero winding on the base.

### 2.1. Two consequences of the transverse form

Use a complex analytic flow box at a regular point. With $t$ a leaf
coordinate constant on the trajectories we have
$$
              \omega=b\,dt,\qquad
              \lambda=d\log b+q(t)\,dt ,
              \qquad d\log b=db/b.                    \tag{2.4}
$$
Here $b$ is a unit. The equation for $d\omega$ gives proportionality of
the difference to $dt$, and closedness removes dependence on the other
coordinate. Thus the polar set through a regular point is a single
invariant plaque. A cycle meeting this set lies on one algebraic
component. In an equilibrium-free closed annulus bounded by periodic
orbits the real polar set is a compact union of finitely many periodic
images. Indeed it is locally a smooth curve without boundary, including
at a contact with the boundary, where it coincides with that boundary.

Where $\lambda$ is regular take a local primitive $u$. The nonvanishing
form $e^{-u}\omega$ is closed. Its local primitives are transverse
coordinates whose changes on connected overlaps are affine. Continuing
around a cycle gives an affine return in such a coordinate. Equivalently
its derivative at the fixed point is
$$
                \exp\int_{\Gamma}\lambda ,
$$
by the variational equation and $\lambda(V)=\operatorname{div}V$.
A fixed point of multiplier one then gives an identity germ. This proves
hyperbolicity for every isolated cycle off the poles. On a simply
connected strip swept from a complete section to its next copy the
primitive can be chosen continuously across the strip. The two copies
of the section differ by the same affine coordinate change throughout.
Consequently two isolated cycles in a common complete return interval
must have a pole between them if both are off the poles.

If $g\omega$ is closed in a finite extension of degree $k$, taking the
normalized trace of the equation for $d\omega$ gives a choice
$$
            \lambda=-\frac{1}{k}d\log\operatorname{Norm}(g).
$$
Indeed differentiation commutes with the sum over embeddings and the
sum of logarithmic differentials is the logarithmic differential of
the product. Multiplying the norm by its conjugate and doubling $k$
makes the choice real. Conversely a solution $\lambda=k^{-1}d\log R$
of (2.1) gives the closed form $R^{-1/k}\omega$ over a finite extension.
The real periods of this choice of $\lambda$ vanish away from the
divisor of $R$, by the primitive $k^{-1}\log|R|$ for real $R$. This
proves the finite-cover assertion.

### 2.2. A real pencil and a scalar linear equation

For the rest of Sections 2 and 3 assume that we are outside the
finite-cover case. The form in (2.1) is unique even over $\mathbb C$,
since a nonzero difference would be a closed rational multiple of
$\omega$. Pass to the saturated foliation of the complex projective
plane. Multiplying a defining differential by a rational function $a$
adds $d\log a$ to its connection in (2.1), so the equations define a
singular transverse affine structure on that surface. Saturation removes
all common divisorial factors from a homogeneous defining form. Denote
the resulting form by $\Omega$ and its coefficient degree by $e+1$.
Homogenizing with the radial relation before cancellation gives $e\le d$.
In local coordinates $\Omega$ is a regular differential with values in
$\mathcal O(e+2)$.

We detail the use of the classification. Lemma 4.3(3)–(5) of the cited
paper provides a rational pullback of a Riccati foliation on a ruled
surface with an invariant section. The map is dominant, since an image
curve transverse to the foliation would give a rational first integral
and a tangent image would pull back to the zero differential. Restricting
the map to the base to a general line shows by Lüroth's theorem that the
base is rational. Move the invariant section to infinity in a rational
coordinate of the ruling. Its invariance kills the quadratic term of
the Riccati equation. After pullback we obtain a base function $X$ and
a fiber function $Y$ with $dX\wedge dY\ne0$.

Take the relative algebraic closure of $\mathbb C(X)$ in
$\mathbb C(x,y)$. It is $\mathbb C(T)$ by the connected-fiber
factorization of the resolved pencil and the same argument with a
general line. Substituting $X=\varphi(T)$ gives rational differentials
$\alpha,\beta$ on the projective line and a rational function $f\ne0$
such that
$$
 \theta=dY-YT^*\alpha-T^*\beta,\qquad
 \omega=f\theta,\qquad \lambda=d\log f+T^*\alpha .       \tag{2.5}
$$
The last identity follows from differentiation and uniqueness. The
equation on the base
$$
                        dz=z\alpha+\beta                 \tag{2.6}
$$
has no algebraic particular solution. Otherwise normalized trace would
give a rational solution $z_0$ and the form
$\theta/(Y-z_0(T))=d\log(Y-z_0(T))-T^*\alpha$ would be closed.

**Lemma 2.2.** A change of coordinate on the base makes $T$ real.
It is then a regular map to $\mathbb{RP}^1$ throughout the real affine
regular set of $V$.

**Proof.** Write $\alpha=dU+\alpha_0$ by partial fractions, where
$\alpha_0$ has at most simple poles. The exact part of $\lambda$ is
$d(U(T))$ and the rest is a sum of constant multiples of logarithmic
differentials of rational functions. This exact part is unique. The
differential of a rational function with a pole of order $j$ has order
$j+1$ there, whereas a sum of logarithmic differentials has at most
simple poles. A rational function without poles on the projective plane
is constant. If $U$ is nonconstant, reality therefore implies
$dT\wedge d\bar T=0$.

If $U$ is constant, at least one residue of $\alpha$ is outside
$\mathbb Q$. Otherwise clearing denominators in (2.5) gives the
finite-cover case. On the rational span of the residues, their
conjugates and $1$, choose a real-valued rational-linear functional
$A$ killing $1$, nonzero on some residue, and satisfying
$A(\bar r)=\pm A(r)$ with a fixed sign. Such a functional is obtained
by taking the even or odd part of a functional on the quotient by
$\mathbb Q$. Let $\delta$ be the logarithmic differential on the line
with residues $A(\operatorname{res}_p\alpha)$. They sum to zero.
On the affine plane,
$$
 T^*\delta=\sum_C A(\operatorname{res}_C\lambda)\,d\log g_C ,
                                                        \tag{2.7}
$$
where $g_C$ defines the irreducible affine divisor $C$ and only nonzero
terms enter the sum. To see this, factor the rational functions in the
partial fractions after substitution. Multiplicities are integers,
and $d\log f$ contributes only integral residues. Conjugation now
preserves the nonzero form in (2.7) up to sign. Again
$dT\wedge d\bar T=0$.

Algebraic dependence and relative algebraic closure give
$\mathbb C(T)=\mathbb C(\bar T)$. Thus $\bar T=M(T)$ with $M$ Möbius.
The antiholomorphic involution $z\mapsto\overline{M(z)}$ fixes
infinitely many values of $T$ at real points by Zariski density.
Sending three such values to $0,1,\infty$ makes it ordinary conjugation.
We change the base coordinate throughout (2.5) accordingly.

It remains to exclude base points at regular points. If $U$ is constant
there are at least two residues outside $\mathbb Q$, since the sum is
zero. Every affine component of either fiber is polar in (2.5), by
multiplication of that residue by a positive integer and addition of
an integer. At a base point the two fibers have distinct local branches,
contradicting (2.4).

For nonconstant $U$ put $W=U(T)$. At a regular point the polar divisor
of $W$ can only be the plaque $t=0$ of (2.4), since a higher pole of
$dW$ cannot cancel against logarithmic terms. Locally the logarithmic
part $\lambda-dW$ has the form $c\,dt/t$ plus a holomorphic form.
Indeed in local factorizations all other logarithmic coefficients cancel.
Consequently the derivative of $W$ along the flow-box coordinate other
than $t$ is holomorphic. The negative Laurent coefficients of $W$ in
$t$ are constants, so at a pole its leading coefficient is a unit.
This makes $W$ a holomorphic map to the sphere there. A base point of
$T$ would lie on the closures of general fibers having distinct values
of $U$, which contradicts continuity of $W$. This proves the lemma.
$\square$

## 3. Tangencies, real fibers and the cycle count

### 3.1. Ramification and the degree of the pencil

In a coordinate $x_1$ centered at a base value $p$, let $h_p$ be the
least positive integer $h$ for which (2.6) has two distinct meromorphic
solution germs after $x_1=t^h$. Put $h_p=\infty$ if none exists. Away
from the poles of the coefficients $h_p=1$. If an exponent $m$ works,
the difference of the solutions has logarithmic derivative equal to the
pulled-back $\alpha$. Thus $\alpha$ has at most a simple pole and
$m\operatorname{res}_p\alpha$ is integral. Averaging a particular
solution over the rotations of the cover gives a meromorphic particular
solution on the base. Writing
$\alpha=r\,dx_1/x_1+dU_1$ with $U_1$ holomorphic, the homogeneous
solution $x_1^r e^{U_1}$ shows that $h_p$ is exactly the denominator
of $r$ in lowest terms. In particular $h_p$ divides every exponent
that works.

Write $T=[A:B]$ with coprime homogeneous polynomials of degree $n$.
Let $R$ denote the radial vector field in three variables and let
$\mathrm{vol}$ be their volume form. The tangency polynomial is given by
$$
      \Omega\wedge(B\,dA-A\,dB)=H\,\iota_R\mathrm{vol},
      \qquad \deg H=e+2n-1 .                            \tag{3.1}
$$
Both differentials annihilate $R$, whose coefficients have no common
factor. This gives the polynomial identity and the degree by homogeneity.
It is nonzero by $dT\wedge dY\ne0$. We retain all factors of the
pencil differential.

**Lemma 3.1.** If $s$ is the number of real values with
$1<h_p<\infty$, then
$$
                   n\max(1,s)\le 2(e-1).                \tag{3.2}
$$

**Proof.** Near a general point of a fiber component of multiplicity
$m$, choose coordinates $t,u$ with $x_1\circ T=t^m$. The vanishing
order in (3.1) is at least $m-1$, and at least $m$ on an invariant
component since the $du$ coefficient of $\Omega$ then vanishes on it.
At a noninvariant component the leaves are analytic graphs $u=u(t)$
through $t=0$. Restricting $Y$ to them gives meromorphic solutions
after the indicated cover. They cannot all coincide, by algebraic
independence of $T,Y$. Hence $h_p$ is finite and divides $m$.
Summing over components with their degrees, the contribution of the
fiber to $\deg H$ is at least $n(1-1/h_p)$, with $1/\infty=0$.

At a pole of $\alpha$ of order $b+1\ge2$ this improves to $(b+1)n$.
In the same coordinates write $T^*\alpha=a(t)\,dt$ and let
$j=\operatorname{ord}_t Y_u$ at the generic point of the component.
The $du$ coefficient of $\theta$ has order $j$. The $u$ derivative of
the $dt$ coefficient is $Y_{tu}-a(t)Y_u$, of order $j-mb-1$ since
$\operatorname{ord}_t a=-mb-1$. Differentiation in $u$ cannot decrease
the generic order, so the $dt$ coefficient has order at most $j-mb-1$.
After saturation the $du$ coefficient vanishes to order at least
$mb+1$. Including the factor $t^{m-1}$ in (3.1) proves the improvement.

The fibers with $h_p=\infty$ already contribute at least $2n$.
Indeed either there is a higher pole, or there are at least two
residues outside $\mathbb Q$. Distinct fibers share no component.
Every further value with $1<h_p<\infty$ contributes at least $n/2$,
giving $ns\le 2(e-1)$. We verify that the total contribution is at
least $5n/2$ even when $s=0$.

If there is a higher pole, the only case needing attention is a single
double pole with $h_p=1$ everywhere else. Put the double pole at
infinity in a coordinate $x_1$. All finite residues are integral.
A rational rescaling of the dependent variable removes the finite
logarithmic terms of $\alpha$ and leaves $c\,dx_1$ for $c\ne0$.
At every finite pole of the new inhomogeneous term there is a meromorphic
particular solution. Subtract from the unknown the sum of their
principal parts, which is rational. The resulting inhomogeneous term
is polynomial times $dx_1$, since its finite principal parts have
vanished. The operator $P\mapsto P'-cP$ is invertible on polynomials
of each bounded degree. This gives a rational solution, a contradiction.

For logarithmic $\alpha$ the only remaining possibility is two
residues outside $\mathbb Q$ with $h_p=1$ elsewhere. The affine
monodromy of the solution space on the punctured sphere is cyclic,
since all other local actions are trivial and the product of the
generators is one. Its generator has multiplier $e^{2\pi i r}\ne1$
at a residue $r\notin\mathbb Q$. Its fixed point gives a single-valued
solution. At each of those two punctures remove the holomorphic part of
$\alpha$ by the local factor $e^{-U_1}$. Dividing the Laurent coefficient
of $x_1^{k-1}dx_1$ of the transformed right hand side by $k-r$ gives the
coefficient of $x_1^k$ of a convergent meromorphic solution. The
homogeneous solution is multivalued, so the single-valued solution
equals this one there. It extends at every other puncture by $h_p=1$.
This would again give a rational solution on the sphere. These
contradictions prove $e+2n-1\ge5n/2$, as required. $\square$

### 3.2. A finite set of real test fibers

Call a cycle vertical if $T$ is constant on it, and horizontal otherwise.
A vertical cycle is algebraic. On a horizontal cycle a value with
$h_p=\infty$ cannot occur. All fiber components there are invariant
by the proof of Lemma 3.1. A complex invariant branch through a
regular point is the local leaf, by uniqueness in a flow box.
Consequently a contact with that fiber would make $T$ constant on
the cycle by analytic continuation.

**Lemma 3.2.** One can choose $\max(1,s)$ general real values, in
advance of the cycles, such that every horizontal limit cycle meets
one of the corresponding fibers. Any prescribed finite set of values may be
avoided in making this choice.

**Proof.** If $s>0$, take one general point from each complementary
arc of the $s$ real values with $1<h_p<\infty$ on the real projective
line. If $s=0$, take any one general real point. A cycle missing the
chosen fibers has image in an open arc containing at most one of those
$s$ values. Its compact connected image misses all points with
$h_p=\infty$. Shrink the arc about the image and take a simply connected
thin complex disk about the resulting compact subarc. It can be chosen
to contain no point with $h_p>1$ except possibly one point $p$ with
finite $h_p$.

There is a meromorphic first integral on the inverse image of this disk.
Indeed, (2.6) has trivial local continuation at points with $h=1$,
and its only possible nontrivial monodromy is cyclic of finite order
dividing $h_p$. The latter follows by using the two meromorphic
solutions on the cover as an affine basis. The finite affine action has
a fixed point by averaging, giving a single-valued solution $z_0$.
The difference $w$ of two distinct solutions has single-valued $k$-th
power for $k=h_p$, or $k=1$ in the absence of $p$. Both $z_0$ and
$w^k$ are meromorphic across the punctures by descent from the local
covers. The function
$$
                    \frac{(Y-z_0(T))^k}{w^k(T)}           \tag{3.3}
$$
is meromorphic near the full cycle, constant on local leaves and
nonconstant by $dT\wedge dY\ne0$. In each regular flow box such a
meromorphic function depends only on the transverse coordinate.
This follows on the set where it is finite by differentiation and
then as a meromorphic identity. In particular it gives a nonconstant
meromorphic germ on a transversal preserved by the return. That germ
is injective on a sufficiently short positive real half-interval.
Indeed after inversion if necessary, project its leading nonconstant
Taylor term onto a real direction with nonzero coefficient and use
strict monotonicity. The increasing return fixing the origin must be
the identity there. This contradicts isolation. $\square$

### 3.3. Vertical fibers and algebraic cycles

**Lemma 3.3.** There are no vertical limit cycles.

**Proof.** Suppose that $T$ is constant with value $p$ on an isolated
cycle. If $h_p$ is finite, apply (3.3) on a small disk about $p$.
The same meromorphic transverse germ excludes isolation. If
$h_p=\infty$, all components over $p$ are invariant. In a sufficiently
thin real collar that fiber consists just of the cycle, by the local
leaf description and compactness. The poles of $\lambda$ in the
collar are likewise confined to the cycle.

On the complement of the poles consider the scalar transport equation
$$
                         du=u\lambda+\omega .
$$
It is flat by (2.1). Locally, writing $\lambda=dv$ reduces it to
$d(e^{-v}u)=e^{-v}\omega$ with closed right hand side. Thus its
affine transport around loops is invariant under homotopy with fixed
base point and changes by conjugacy if the base point moves.
Start on a short transverse half-interval at $t$ close to the cycle.
Follow a full return to $h(t)$ and close along the interval. This loop
lies in the punctured collar. Its transport is nonidentity. Starting
at $u=0$ gives zero along the flight, whereas on the closing segment
the integrating factor is positive and the restriction of $\omega$
has constant strict sign. Since $h(t)\ne t$, the final value is nonzero.

The loop projects into a small real interval on one
side of $p$, away from $p$. Its compact image lies in a simply
connected complex disk missing the poles of $\alpha,\beta$ by taking
the collar sufficiently small first. In a thin complex neighborhood
of the loop the forms $\lambda,\omega$ are regular, $T$ is defined,
and its values stay in that disk. Perturb the loop there to avoid
the zeros and poles of $f$ and poles of $Y$. Such a perturbation is
possible by transversality to the smooth strata of complex divisors,
which have real codimension at least two. For this loop the change
$u=f(Y-z)$ identifies transport with (2.6) along its projected loop,
by (2.5). A holomorphic linear equation on a simply connected disk
has trivial transport around closed paths. Conjugacy gives identity
on the original loop, a contradiction. $\square$

Resolve the pencil by point blowups $\pi:M\to\mathbb P^2$ over its
base points and write $\widetilde T:M\to\mathbb P^1$ for the resulting
morphism. By Lemma 2.2 these blowups leave the regular real cycles
unchanged. Write
$$
               \pi^*\Omega=F\,\pi^*\theta ,
$$
where $F$ is a rational section of $\pi^*\mathcal O(e+2)$. Keep the
zeros of the differential pullback on the left. Along any irreducible
divisor dominating the base, including an exceptional divisor, $F$
has no pole. At its general point the pulled-back base forms are
regular. If $Y$ has a pole of order $l\ge1$, the normal derivative
gives $\theta$ a pole of order $l+1$. If $Y$ is generically finite
there, $\theta$ is regular and cannot vanish identically as a covector
along the divisor. Even the vanishing of its restriction to the
tangent direction would give an algebraic solution of (2.6) in the
function field of the divisor. Thus $F$ has nonnegative order in
both cases.

A horizontal algebraic cycle has an irreducible invariant carrier
dominating the base. Indeed an irreducible factor vanishing on an
arc vanishes along the whole cycle by analyticity, and its derivative
along the field vanishes on the same irreducible curve by Bézout.
On its strict transform the finite alternative for $Y$ is excluded
by invariance. If its pole order there is $l$, the section $F$ has
order $l+1$, since $\Omega$ is saturated and $\pi$ is an isomorphism
at a general point of the original carrier. In an affine frame
$\omega$ differs from $\Omega$ by a polynomial unit at the generic
point of this carrier, which contains regular real points. By (2.5)
$\lambda$ has a simple pole there of residue
$\rho_C=\operatorname{ord}_C F=l+1\ge2$. This residue holds along
the entire cycle by (2.4). In particular the algebraic limit cycles
are exactly the polar limit cycles, by Lemma 3.3 and Section 2.1.

We use a parity property of real pencils. Since $T$ is real, write it
as a quotient over $\mathbb R$ and homogenize to obtain coprime real
representatives $T=[A:B]$. On any regular affine cycle $C$ avoiding
the base points, $T|_C$ factors through the circle by
$$
      C\longrightarrow S^1,\qquad z\longmapsto
      \frac{(A(z),B(z))}{\sqrt{A(z)^2+B(z)^2}},
      \qquad S^1\longrightarrow\mathbb{RP}^1 .
$$
Here the representatives are evaluated in the affine chart. Orient
the projective line so that the last map has degree two. Write $w_C$
for the degree of the first map. Every attained regular value of
$T|_C$ has at least two preimages. Indeed its signed count is $2w_C$,
so its unsigned count is even and at least $2|w_C|$.

Apply Lemma 3.2 to any finite selection of algebraic limit cycles.
The sample values can be chosen regular for all their restrictions,
since the maps are nonconstant and analytic on compact circles.
Choose smooth fibers avoiding vertical components of the divisor
of $F$ and exceptional intersection values. On each sampled fiber
$F$ is regular, generically nonzero, and has zeros of total degree
$(e+2)n$ by the projection formula. At a hit the zero order on the
fiber is at least $\rho_C$. For $w_C\ne0$ every sample is attained,
and for $w_C=0$ at least one is attained. Distinct cycles give
distinct hits. Summing over the samples and dividing by two gives
$$
 \begin{aligned}
  2L_{\rm alg}
   &\le\sum_{C\ {\rm algebraic}}\rho_C\max(1,|w_C|)\\
   &\le \tfrac12(e+2)n\max(1,s)\le (e+2)(e-1).
 \end{aligned}                                             \tag{3.4}
$$
The estimate passes from finite selections to the whole set.

### 3.4. Return multiplicity and winding

We record a local identity valid for any real solution of
(2.1). On a small transversal write $\omega=b(t)\,dt$,
$\lambda-d\log|b|=q(t)\,dt$ after restriction, and let $h$ denote
the increasing return fixing $0$. The period on the loop given by a
nearby turn followed by the short segment from $h(t)$ to $t$ is
$$
               K=\log h'(t)-\int_t^{h(t)}q(z)\,dz .       \tag{3.5}
$$
Indeed $\mathcal L_V\omega=(\operatorname{div}V)\omega$ and the
derivative of the return time contributes a vector killed by $\omega$.
The integral on the flight is therefore
$\log|b(h(t))h'(t)/b(t)|$. Adding the section integral gives the formula.

If $K=0$ and the cycle is isolated, $q(t)\,dt$ must have a simple
pole with residue equal to the vanishing order of $h(t)-t$. For
$h'(0)=\mu\ne1$ a regular integrand has zero limiting integral, and
a pole of order $p>1$ gives a divergent leading term proportional to
$(\mu^{1-p}-1)t^{1-p}$. A simple pole must have residue one.
For $h(t)=t+A t^k+O(t^{k+1})$, $A\ne0$, $k\ge2$, the left side
$\log h'(t)$ of the equality with the integral starts with
$kA t^{k-1}$. An integrand with leading term $c t^{-p}$ contributes
$cA t^{k-p}(1+O(t))$, forcing $p=1$ and $c=k$.

Conversely if $h'(0)=1$ and the pole is simple, both terms of
(3.5) tend to zero. The period is constant on a thin open side
by closedness. Hence every algebraic cycle in the present branch
has either $m_C=1$ or $m_C=\rho_C$. Its nearby period is nonzero
in the former case, since its limit is $(1-\rho_C)\log h'(0)$.

Let $C$ be any oriented smooth loop in the regular real set off the
poles of $\lambda$. Define $\delta$ to be the
logarithmic differential on the base with residues
$\operatorname{Im}\operatorname{res}_p\alpha$. Formula (2.7) applies
also to this functional, including when $\alpha$ has a higher pole.
The resulting form $T^*\delta$ is anti-real since $\lambda$ is real,
so $\bar\delta=-\delta$ by injectivity of pullback. Its residues are
real, hence it has no real pole. We have
$$
         \int_C\lambda=\int_C i T^*\delta
            =\deg(T|_C)\int_{\mathbb{RP}^1} i\delta .      \tag{3.6}
$$
Indeed the exact part has zero period, and in the logarithmic part
a real residue times a winding number times $2\pi i$ contributes zero
to the real part. Factoring the rational functions first removes all
canceled divisors. The exact primitive has no pole on $C$ by the
order argument of Lemma 2.2. This proves (3.6).

**Hyperbolic cycles on the same annulus.** Apply Theorem 1.1 to any
finite selection and complete each nonsingleton interval by including
all its fixed points as in Section 1.1. Orient every periodic image by
the flow. These orientations agree in annular homology, since the
images cross a common transverse arc in the same direction. By
Lemma 2.2 the map $T$ is defined throughout the annulus. All sufficiently
close parallel loops avoiding the poles therefore have the same signed
degree over the real circle. Formula (3.6) gives one common value $K$
for their periods. On an algebraic cycle the local loop of (3.5)
is just such a parallel in homology on its side. Indeed the nearby
flow segment and its short closing arc lie on one side in a thin
collar and tend to one turn. Shrinking the collar excludes every
other polar component by the flow-box description. On a nonalgebraic
cycle the period can be read directly on the cycle. Consequently
$$
 \log M_C=
 \begin{cases}
 K &\text{on a nonalgebraic cycle},\\
 K/(1-\rho_C)&\text{on an algebraic cycle}.
 \end{cases}                                               \tag{3.7}
$$
Here the second line uses the limit in (3.5) for a simple pole,
including multiplier one. The two alternatives follow from
$\rho_C\ge2$.

* If $K=0$, all cycles in the interval are algebraic and have
  $m_C=\rho_C\ge2$.
* If $K\ne0$, every cycle in the interval is hyperbolic. The signs
  of $\log M_C$ alternate by Section 1.1, so algebraic and
  nonalgebraic cycles alternate as well. Every nonalgebraic cycle on
  the interval has the same multiplier $e^K$.

In particular any gap between consecutive selected nonalgebraic
cycles contains a hyperbolic algebraic limit cycle. This conclusion
allows other unselected cycles inside the gap.

Let $J$ count the hyperbolic algebraic limit cycles. Apply the
grouping to any finite selection of nonalgebraic cycles. Gaps in
different groups use different algebraic cycles, since every
intermediate essential circle has the same record as the boundaries
of its own annulus. Put $G=d(2d-1)$ and $D_e=(e+2)(e-1)$.
By (3.4) we obtain
$$
 L_{\rm tr}\le G+J\le G+D_e/2\le(5d^2-d-2)/2 .
$$
This proves (2.2). A hyperbolic algebraic cycle uses at most two
units, one for itself and one for a gap. Every other algebraic cycle
has $m_C=\rho_C$. Hence
$$
 \sum_C m_C\le G+\sum_{C\ {\rm algebraic}}\rho_C
               \le G+D_e\le 3d^2-2 .
$$
This completes the proof of Theorem 2.1. $\square$

### 3.5. Joint restrictions on the multipliers

**Corollary 3.4.** Outside the finite-cover case all logarithms of
return multipliers are rational multiples of a single real number
$\Lambda$. More precisely, with the flow orientation on $C$,
$$
 \log M_C=
 \begin{cases}
      w_C\Lambda &\text{for a nonalgebraic cycle},\\
      -w_C\Lambda/(\rho_C-1)&\text{for an algebraic cycle},
 \end{cases}
 \qquad |w_C|\le n^2.                                     \tag{3.8}
$$
In particular any two nonzero logarithms have rational ratio, and
the nonalgebraic cycles have at most $2n^2$ distinct multipliers.
If $\Lambda=0$, all cycles are algebraic with order at least two.
If $J$ is as above and $L_{\ge j}$ counts all cycles of return
order at least $j$ for an integer $j\ge2$, then
$$
  2J+jL_{\ge j}\le D_e,\qquad
  L_{\rm tr}\le G+\tfrac12(D_e-jL_{\ge j}).                \tag{3.9}
$$

**Proof.** Put $\Lambda=2\int_{\mathbb{RP}^1}i\delta$ with
$\delta$ as in (3.6). For every cycle, including a singleton, a
nearby parallel has degree $2w_C$ by Lemma 2.2. Equations (3.5)
and (3.6) give (3.8). The ratios are rational since each $\rho_C$
is an integer at least two. To bound $w_C$, choose an arbitrarily small
regular value $(a,b)$ of the real polynomial map $(A,B)$ missing
the image of $C$, with the segment from zero to $(a,b)$ also
missing that image. The winding number up to orientation is the
signed number of its preimages in the enclosed disk, by the degree
formula. Regular preimages are simple intersections of $A-a$ and
$B-b$ and survive removal of any common factors. Bézout gives at
most $n^2$ of them. Finally, (3.4) charges each of the $J$ cycles
at least two and each cycle of order at least $j$ at least $j$.
Together with $L_{\rm tr}\le G+J$ this proves (3.9). $\square$

## 4. Quadratic growth and rational inverse integrating factors

### 4.1. Replication and the limiting constants

**Theorem 4.1.** Let $a(d)$ be the maximum number of nonalgebraic limit
cycles among all degree-at-most-$d$ fields satisfying (2.1), and
$b(d)$ the maximum total number of limit cycles among those outside
the finite-cover case. Write $b_*(d)$ for the corresponding maximum
of the sum of return multiplicities. Set an empty maximum equal to
zero. For $h$ equal to $a,b$ or $b_*$,
$$
 \left\lfloor\frac{d+1}{4}\right\rfloor^2\le a(d)\le b(d)\le b_*(d),
 \qquad
 \lim_{d\to\infty}\frac{h(d)}{d^2}
       =\sup_{j\ge1}\frac{h(j)}{(j+1)^2}.                 \tag{4.1}
$$
The limiting constant for $a$ lies in $[1/16,5/2]$. Both constants
for $b,b_*$ lie in $[1/16,3]$.

**Proof.** We give the details of the seed because the algebraicity
of its cycle matters. Use the cubic system of
[Benterki and Llibre](https://ejde.math.txstate.edu/Volumes/2012/78/benterki.pdf)
in coordinates $X,Y$. Write $U=X^2+Y^2$, $D=X^2-XY+Y^2$ and put
$$
 V=(X+(Y-X)D,\ Y-(X+Y)D),\qquad
 \lambda=\frac{dD}{D}+2\frac{X\,dY-Y\,dX}{U}.
$$
Differentiation gives (2.1). Away from the origin the angle
$\phi=-\arg(X+iY)$ has speed $D>0$ and
$$
        \frac{dU}{d\phi}=-2U+\frac{2}{1+\tfrac12\sin(2\phi)} .
$$
One turn acts affinely, with slope $e^{-4\pi}$ and positive intercept.
Its positive fixed point gives a positive solution throughout the
turn by variation of constants, hence a hyperbolic cycle. On an arc
parameterized by $t=Y/X$ one obtains
$$
             \frac{dU}{dt}=\frac{2U}{1+t^2}
                           -\frac{2}{t^2-t+1}.
$$
If the arc were algebraic, substitution of $(X,tX)$ in its polynomial
relation would make $X$ and $U$ algebraic over $\mathbb C(t)$. At a
root of $t^2-t+1$ the homogeneous coefficient is holomorphic. A local
holomorphic nonvanishing integrating factor leaves a simple pole of
nonzero residue on the right, giving a nonzero additive change on
each circuit about the root. Continuation from the arc along a path
avoiding the finitely many singularities thus produces infinitely many
branches. This excludes algebraicity and, by Section 2.1, the
finite-cover case.

For replication we use the separate-variable construction of
[Eshkobilov, Kadyrov and Mamayusupov, Theorem 1](https://arxiv.org/pdf/2604.12883).
Take any finite family of cycles of a field of degree at most $j$.
Enclose them in the interior of a rectangle. A pair of rescaled
Chebyshev polynomials of degree $m$, one in each variable, gives a map
$\rho=(p(x),q(y))$ with $m^2$ disjoint open rectangles mapping
diffeomorphically onto a common open rectangle containing that family.
This follows from $T_m(\cos u)=\cos(mu)$ on the $m$ successive
monotonicity intervals. Define $W$ by
$$
       \omega_W=\rho^*\omega,\qquad
       W=((Q\circ\rho)q',\ (P\circ\rho)p').
$$
It has degree at most $(j+1)m-1$. On each rectangle the image field
is multiplied by the nonvanishing Jacobian, so isolation is preserved
even when time is reversed. The local return is analytically conjugate
to the original return or its inverse, both of which have the same
order of contact with the identity. Nonalgebraicity is preserved because the
two polynomial components of $\rho$ on an algebraic carrier would be
algebraically dependent, forcing an algebraic relation on the original
cycle. Equation (2.1) pulls back as a rational identity. Moreover the
function field extension of $\rho$ is finite. If the pullback were in
the finite-cover case, composition of extensions would put the original
field in the same case.

Thus $h((j+1)m-1)\ge m^2 h(j)$, and the seed gives the stated lower
bound. The inequality $a(d)\le b(d)$ follows from vanishing in the
finite-cover case. Taking $m=\lfloor(d+1)/(j+1)\rfloor$ and keeping
$j$ fixed shows that the lower limit of $h(d)/(d+1)^2$ is at least
$h(j)/(j+1)^2$. The upper limit cannot exceed their supremum.
Theorem 2.1 bounds it from above, proving (4.1). $\square$

### 4.2. Reduction to integer residues in the finite-cover case

In the finite-cover case choose $\lambda=N^{-1}d\log R$ with real
rational $R$ and $N\ge1$ as in Section 2.1. The periods in (3.5)
vanish on every sufficiently near parallel loop. Thus every isolated
cycle has
$$
       \operatorname{ord}_C R=N m_C,\qquad
       m_C=\operatorname{ord}_0(h_C(t)-t)\ge1,           \tag{4.2}
$$
where the order on the left is taken along the irreducible carrier.
The cycle avoids any common polynomial factor of the field. The formula
also holds after saturation with the corresponding change in $R$.

### 4.3. A period test for rational inverse integrating factors

We give a criterion in the finite-cover case with $N=1$ which allows
unbounded degrees of the carriers. Put $\xi=\omega/R$. This is a
closed real rational differential. Write
$$
 \xi=dU+\sum_j c_j\,d\log f_j,\qquad
 \gamma=\sum_j i\operatorname{Im}(c_j)\,d\log f_j,       \tag{4.3}
$$
where $U$ is real rational, and the $f_j$ are distinct complex affine
irreducible polynomials up to scalars, paired under conjugation. To see
this, take partial fractions of the $dx$ coefficient over a splitting
field of $\mathbb C(y)$. Closedness forces the $y$ derivative of each
residue to vanish, as the $x$ derivative of a rational function has
zero residue and moving a pole only contributes higher powers. These
constants are in $\mathbb C$ and agree on conjugate roots over
$\mathbb C(y)$. Subtract the corresponding logarithmic differentials.
The remaining $dx$ coefficient has a rational primitive in $x$, obtained
by termwise integration and field trace. Subtract its differential.
Closedness leaves a rational form in $y$ alone, so ordinary partial
fractions finish the decomposition. Conjugation and averaging give the
real choice asserted.

For $b\in\mathbb R$ and a rational-linear map $A$ on the rational span
of the $c_j$ with values in $\mathbb C$ commuting with conjugation, put
$$
                  \xi_{b,A}=b\,dU+\sum_j A(c_j)\,d\log f_j .
$$

**Theorem 4.2.** If $\gamma=0$, the field has no limit cycles. Suppose
$\gamma$ belongs to a real linearly independent family of $r\ge2$
forms $\xi_{b,A}$ whose pairwise wedge products vanish. Then
$$
           L\le\sum_C m_C\le
           \frac{(d+2)(d-1)}{2\max(2,r-1)} .               \tag{4.4}
$$
In particular one other independent form with zero wedge against
$\gamma$ suffices.

**Proof.** Around an isolated cycle a sufficiently close parallel loop
on either side has nonzero $\xi$ period. Otherwise the closed form
would have a single-valued primitive on that side of a thin collar.
Its restriction to a transverse half-interval is strictly monotone
since $\xi$ has neither zeros nor poles in the open collar on that
side. This follows from the local expression $a(t)\,dt$ for a closed
defining differential and compactness. The return preserves the
primitive and hence would be the identity. Real periods in (4.3)
equal those of $\gamma$ by the winding calculation of (3.6). This
proves the first assertion. By (4.2) the pole order of $\xi$ at the
cycle equals $m_C$.

We record three facts about a form $\zeta=\xi_{b,A}$, valid also
after point blowups. Its poles are among the poles of $\xi$. At a
generic divisor the residue is transformed by $A$, since orders of
functions are integers, and higher poles can only come from $dU$.
Moreover $\zeta$ evaluates regularly on a local generator of the
saturated foliation. Indeed a nonzero logarithmic residue occurs only
on an invariant divisor, where evaluation of $dt/t$ in a local
equation $t$ of the divisor is regular. This applies to the original
logarithmic sum as well, giving regular evaluation of $dU$ by
$\xi(V)=0$ in any local generating frame. These assertions at generic
divisors suffice for regularity of a rational function in a smooth
local frame.

Finally, on a divisorial zero $D$ of $\xi$, the restriction of
$\zeta$ to the tangent of $D$ vanishes. Choose a rational uniformizer
$t$ and write $f_j=t^{a_j}u_j$ with units at the generic point. The
residue sum $\sum a_jc_j$ vanishes and $U$ is regular generically.
On the projective normalization of $D$ we have
$$
          d(U|_D)+\sum c_j\,d\log(u_j|_D)=0 .
$$
Taking residues at each point gives zero for the corresponding sums
of orders. Expand the $c_j$ in a rational basis and clear denominators.
For each basis coordinate the resulting integer product of the
$u_j|_D$ has zero divisor, hence is constant. Thus each coordinate
logarithmic differential vanishes, as does its image under $A$, and
$d(U|_D)=0$. This proves the third fact.

Write the independent forms as $\zeta_1=\gamma,\ldots,\zeta_r$.
The ratio $u=\zeta_2/\gamma$ is real rational and nonconstant. By
closedness $du\wedge\gamma=0$, so $\zeta_j=v_j\,du$ and
$dv_j\wedge du=0$. The field generated by $u$ and all $v_j$ has
transcendence degree one. Restricting the tuple to a general real
line maps dominantly to its image curve since $u$ stays nonconstant.
Lüroth's theorem gives a common real pencil $T$ with
$\zeta_j=T^*\eta_j$ for real rational differentials on the sphere.

Take an arbitrary nonempty finite selection of cycles and one nearby
parallel loop for each. A generic real linear combination $\eta$ of
the $\eta_j$ has pole divisor the componentwise maximum of their pole
divisors, and $\zeta=T^*\eta$ has nonzero period on each chosen loop.
These requirements exclude finitely many proper linear subspaces,
using the periods of $\gamma$. Write $q$ for the total pole order of
$\eta$ and $n$ for the pencil degree. A pole of order $s$ pulls back
on a component of multiplicity $h$ to order $1+h(s-1)$. The loops
therefore avoid every pole fiber, including all base points. Their
images on the real circle have nonzero degree, for otherwise the
integral vanishes, and in particular $\eta$ has no real pole. There
are at least two distinct poles in conjugate pairs. Consequently no
base point can lie on a regular real cycle, since two distinct invariant
polar fibers would meet there. By homotopy every selected cycle also
maps onto the full real circle. The real dimension of differentials
on the sphere bounded by this pole divisor is $q-1$, by partial
fractions. Thus $q\ge r+1$ and $q$ is even, in particular $q\ge4$.

The tangency polynomial (3.1) is nonzero. Otherwise $T$ would be a
rational first integral, contradicting isolation by the transverse germ
argument for (3.3). At a component of multiplicity $h$ over a pole of
order $s$, regular evaluation of $\zeta$ on a local generator implies
vanishing of the derivative of a base parameter along that generator
to order at least $hs$. This is exactly the order estimate for (3.1)
in the corresponding trivialization. Summing gives
$nq\le e+2n-1$ and $n(q-2)\le e-1$.

On the resolved pencil write $\pi^*\Omega=F\pi^*\xi$. On every
horizontal divisor $\pi^*\xi$ has no divisorial zero, by the third
fact above, since the restriction of $T^*\eta$ there is nonzero.
Thus $F$ has no horizontal pole. Its restriction to a general real
fiber has zeros of total degree $(e+2)n$ as in Section 3.3. Each
selected cycle has nonzero degree over the base. The circle lift in
Section 3.3 makes this degree even. Choosing the value regular for
all the selected restrictions therefore gives at least two distinct
hits per cycle, each of order at least $m_C$ by (4.2). Hence
$$
           2\sum_{C\ {\rm selected}}m_C\le(e+2)n
                    \le (d+2)(d-1)/(q-2).
$$
Since $q-2\ge\max(2,r-1)$, arbitrariness of the selection proves
(4.4). $\square$

### 4.4. Hyperbolic cycles under polynomial pullback

**Proposition 4.3.** For a polynomial map $\pi=(p,q)$ take the full
field $W=\operatorname{adj}(D\pi)(V\circ\pi)$, keeping all common
factors. Put $J=\det D\pi$. Every limit cycle $C$ of $W$ projects onto
a limit cycle $\Gamma$ of $V$. In compatible local sections,
$$
 r_C=\frac{1}{T_\Gamma}\int_0^{T_C}J(z(t))\,dt
       \in\mathbb Z\setminus\{0\},\qquad
 R_C\simeq R_\Gamma^{\,r_C},\qquad M_C=M_\Gamma^{r_C}.       \tag{4.5}
$$
Here $z$ parametrizes $C$ by flow time and $T_C,T_\Gamma$ denote
least periods. In particular the exact return order is preserved.
For $a=\deg p,b=\deg q$ both positive, any one target cycle satisfies
$$
                  \sum_{\pi(C)=\Gamma}|r_C|\le ab.          \tag{4.6}
$$
For the cubic field of Section 4.1 this yields the exact maximum
$$
            \max_{\pi:\,\deg W\le d} L(W)
                 =\left\lfloor\frac{d+1}{4}\right\rfloor^2 . \tag{4.7}
$$
All its pullback limit cycles are hyperbolic and nonalgebraic.

**Proof.** The identities $D\pi\,W=J\,V\circ\pi$ and
$\omega_W=\pi^*\omega_V$ hold even on $J=0$. The target field
does not vanish over a regular source orbit. A short transverse arc
$\sigma$ there projects to an embedded transversal after shrinking,
because $\omega_V((\pi\circ\sigma)')=\omega_W(\sigma')\ne0$.

For a nearby flight $z_s(t)$ from $\sigma(s)$ with return time $T(s)$,
uniqueness gives
$$
 \pi(z_s(t))=\phi_V^{\tau_s(t)}(\pi(\sigma(s))),\qquad
 \tau_s(t)=\int_0^t J(z_s(v))\,dv .
$$
This holds also through reversals of signed time. At a first finite
endpoint of the target existence interval the projected points would
have a finite limit, allowing continuation by local existence.
If $\tau_0(T_C)=0$, the end hits of nearby flights on the projected
section occur at signed times tending to zero. A flow box forces
these times to be zero. Injectivity on the section gives an identity
return, contrary to isolation. A nonzero net time closes the target
orbit and equals $r_C T_\Gamma$. By transverse uniqueness of the hit
near that time, the return is the indicated iterate, with inverse
iteration for a negative exponent. A nonzero iterate of an increasing
germ has the same fixed points. For multiplier one its first nonzero
displacement coefficient is multiplied by $r_C$, and for a positive
multiplier different from one the power still differs from one.
Thus the target cycle is isolated and the order is unchanged.

The signed time also gives the topological degree $r_C$ on the two
oriented circles. Choose a simultaneous regular value $w\in\Gamma$
for any finite selection of these restrictions. Each cycle supplies
at least $|r_C|$ distinct preimages. At them $J\ne0$, so they are
simple intersections of $p=w_1$ and $q=w_2$. No common factor can
pass through such a point. Remove any common factors and apply
Bézout to obtain (4.6). If $J$ vanishes identically there is no
limit cycle by the zero-time argument.

For the cubic, the angular equation of Section 4.1 has positive
speed and its one-turn map is increasing with just one fixed point.
It has no other periodic points, so the target has exactly one
periodic image. Its lifts have multipliers $\exp(-4\pi r_C)$.
An algebraic lift would give an algebraic relation between $p$ and
$q$ on its irreducible carrier and hence on the entire target cycle,
which was excluded in Section 4.1. Also the pullback of the closed
form there is defined wherever $W\ne0$, since $V$ vanishes at the
origin and the poles on the real plane lie only there.

Let $m=\max(\deg p,\deg q)\ge1$. With subscript $m$ denoting the
homogeneous parts of degree $m$, contraction of the candidate term
of degree $4m-1$ in $\omega_W$ with the radial vector gives
$$
 m(q_m Q_3(p_m,q_m)-p_m P_3(p_m,q_m))
       =m(p_m^2+q_m^2)D(p_m,q_m)\not\equiv0.
$$
Positive definiteness of $D$ proves that $\deg W=4m-1$.
Thus (4.6) bounds the count by $m^2$, attained by the product
construction of Section 4.1. Constant maps give the zero field,
covering $d<3$. This proves (4.7) and the lower bound in
Proposition 1.3. $\square$

**Corollary 4.4.** Let $b_{\rm hyp}(d)$ be the maximum number of
hyperbolic cycles outside the finite-cover case. Then
$$
 a(d)\le b_{\rm hyp}(d)\le b(d),\qquad
 \lim_{d\to\infty}\frac{b_{\rm hyp}(d)}{d^2}
   =\sup_{j\ge1}\frac{b_{\rm hyp}(j)}{(j+1)^2}\in[1/16,3].
$$

**Proof.** The first inequality uses both assertions about
nonalgebraic cycles in Theorem 2.1. The product maps in Section 4.1
preserve the class and each copied cycle is hyperbolic by (4.5).
The same floor estimate proving (4.1) gives the limit. $\square$

### 4.5. The extremal count for a fixed target

**Theorem 4.5.** Fix a target field $V$ of degree $n\ge1$ and count
either all limit cycles, only hyperbolic cycles, or only cycles of
a fixed exact return order. Suppose the chosen count on $V$ is
$k<\infty$. Denote the same count on a full polynomial pullback by
$L_\circ(W)$ and its maximum under $\deg W\le d$ by $M_V(d)$.
For positive integers $a,b$,
$$
 \begin{aligned}
 \max_{\deg p\le a,\ \deg q\le b} L_\circ(W)&=kab,\\
 k\left\lfloor\frac{d+1}{n+1}\right\rfloor^2
                  &\le M_V(d)\le kd^2,\\
 \lim_{d\to\infty}\frac{M_V(d)}{d^2}
      &=\sup_{j\ge1}\frac{M_V(j)}{(j+1)^2}.
 \end{aligned}                                             \tag{4.8}
$$
If the top homogeneous part $V_n$ satisfies
$\det(z,V_n(z))\ne0$ on $\mathbb R^2\setminus\{0\}$, equality
holds in the lower bound for every $d$.

**Proof.** Proposition 4.3 preserves the chosen counting rule and
gives the upper bound $kab$. Separate polynomials of degrees $a,b$
with full real branches over a rectangle enclosing the $k$ cycles
attain it, by the construction of Section 4.1. Taking equal degrees
gives the displayed lower bound. Under the condition on $V_n$ the
radial contraction used for (4.7) is
$-m\det((p_m,q_m),V_n(p_m,q_m))\not\equiv0$ for $m\ge1$.
Thus $\deg W=(n+1)m-1$, proving equality in that case.

To obtain the upper bound in the actual degree even when leading
terms cancel, fix one target cycle $\Gamma$ and any nonempty finite
selection above it. Write $W=(A,B)$. Each selected cycle crosses
both signs of $A$, the time derivative of its nonconstant first
coordinate. Take a small common regular level $A=\epsilon$ for
the plane and the restrictions to the selected cycles. We can also
require $A-\epsilon$ coprime to $WA$: the latter polynomial is
nonzero since $A$ varies on the cycles, and distinct levels have no
common factor. There are at most $d(2d-1)$ tangency points by
Bézout. The smooth level has at most $d$ noncompact components.
Each is a properly embedded line with two ends going to infinity.
For any finite collection a sufficiently large generic circle meets
each in at least two points and has at most $2d$ intersections.

Remove the tangencies. Each noncompact component yields one more
arc than its number of tangencies. Each cut circle yields as many
arcs as cuts. For an oriented remaining arc $\sigma$,
$\omega_V((\pi\circ\sigma)')=\omega_W(\sigma')$ has constant
strict sign. Hence the projected path can cross the Jordan curve
$\Gamma$ at most once by alternating entry and exit, even when
the projection has self-intersections. An uncut circle gives no
crossing at all. Each selected cycle requires at least two hits,
so their number is at most $(d(2d-1)+d)/2=d^2$. Sum over the $k$
targets. This also proves that the integer maximum is attained.

Successive full pullbacks compose by the chain rule for one-forms.
Replicating a maximizing pullback gives
$M_V((j+1)m-1)\ge m^2M_V(j)$. Taking
$m=\lfloor(d+1)/(j+1)\rfloor$ as in (4.1) proves the limit.
$\square$

**Corollary 4.6.** Consider the class in Proposition 1.3 with
$d\lambda=0$, or the class with the weak sign condition there.
In either class let $\mathcal E(d)$ be the maximum total count, the maximum
hyperbolic count, or the maximum hyperbolic nonalgebraic count.
Put $c=1$ for the closed case and $c=3$ for the weak sign case. Then
$$
 \lim_{d\to\infty}\frac{\mathcal E(d)}{d^2}
       =\sup_{j\ge1}\frac{\mathcal E(j)}{(j+c)^2}
       \in [1/16,c+1].
$$

**Proof.** For a field of degree at most $j$ use the product map
$\pi$ of degree $m$ in Section 4.1. With $W,J$ as in (4.5),
$\mu=\pi^*\lambda$ is defined on $\{W\ne0\}$ and satisfies
$d\omega_W=\mu\wedge\omega_W$. It is closed in the first case.
In the second take $Z=JW$, of degree at most $(j+3)m-3$. On its
regular set $\nu=\mu+dJ/J$ satisfies
$$
 d\omega_Z=\nu\wedge\omega_Z,\qquad
 d\nu=(A\circ\pi)J\,dx\wedge dy .
$$
On each regular component $J$ has constant strict sign and the
image lies in one regular component of the original field. This
proves the sign condition. On the copying rectangles $J$ never
vanishes, so all three counts satisfy
$\mathcal E((j+c)m-c)\ge m^2\mathcal E(j)$. Use $m=\lfloor(d+c)/(j+c)\rfloor$
and the proof of (4.1). Propositions 1.3 and 4.3 supply the two
bounds on the limit. $\square$

**Corollary 4.7 (prescribed stability).** Choose one of the counts
$a(d)$ or $b_{\rm hyp}(d)$ and denote it by $h(d)$. Restrict the
same maximum to counting attracting cycles, denoting the result by
$h_-(d)$. The repelling maximum is equal to it. If
$c_h=\lim h(d)/d^2$, then
$$
 \lim_{d\to\infty}\frac{h_-(d)}{d^2}
    =\sup_{j\ge1}\frac{h_-(j)}{(j+3)^2}
    \in [c_h/2,c_h].
$$
For $b_{\rm hyp}$ this limit is at most $5/2$.

**Proof.** Reversing the field preserves the class and exchanges
the two signs, so $h/2\le h_-\le h$. For a product map of degree
$m$ use $Z=JW$ as in Corollary 4.6. On each copying rectangle
$D\pi\,Z=J^2V\circ\pi$ preserves forward time orientation.
The connection changes to $\pi^*\lambda+dJ/J$, which is closed
and rational. A finite algebraic integrating factor for $Z$ would
give one for $W$ by multiplication by $J$, hence one for $V$ by
the finite extension argument of Section 4.1. Thus the same
replication proof with shift three applies to $h_-$. For the total
hyperbolic count outside the finite-cover case the gap argument
of Proposition 1.6 gives $2h_-(d)\le b(d)+G$. Use (2.3) and divide
by $2d^2$. $\square$

## 5. Periods on a curve after a cyclic cover

The finite-cover problem admits a second geometric estimate. It treats
arbitrary covering orders when the periods come from a curve. We
retain the integer $m_C$ in (4.2), so the count includes tangency
orders of parabolic returns.

### 5.1. The period hypothesis

Write $\lambda=N^{-1}d\log R$ with $R$ real, taking $N$ to be the
least common denominator of the affine residues. This is possible by
factoring the rational function and normalizing conjugate factors.
Let $p:X\to\mathbb P^2$ be a smooth projective model of the normalized
cover $w^N=R$. It is connected, since continuation about the divisors
generates the full group of $N$-th roots of unity by minimality of
the denominator. Write $G$ for this cyclic deck group and $\tau$ for
conjugation. On $X$ put
$$
                     \xi=p^*\omega/w,\qquad d\xi=0.
$$
We use resolution of normal surfaces and elimination of indeterminacy
for maps to curves. The minimal resolution and subsequent blowups of
whole finite sets of base points preserve the actions involved.

Let $\phi:X\dashrightarrow B$ be a nonconstant rational map to a
smooth projective curve of genus $g$, equivariant for $G$ and $\tau$,
with $\tau$ acting antiholomorphically. Let $S\subset B$ be a finite
invariant set and $\chi:H_1(B\setminus S,\mathbb Z)\to\mathbb C$
a nonzero additive homomorphism nonzero on each puncture loop.
Assume for some rational-linear $A:\mathbb C\to\mathbb C$ that
$$
           A\left(\int_c\xi\right)=\chi(\phi_*[c])         \tag{5.1}
$$
for all loops in a common dense Zariski open where both sides are
defined. A cycle is counted if on at least one lift of its collar a
nearby parallel loop gives a nonzero left hand side. The lifts and
this test are justified below.

**Theorem 5.1.** If $\delta=2g-2+|S|>0$, then
$$
                \sum_{C\ {\rm counted}}m_C
                         \le6(d+2)(d-1).                \tag{5.2}
$$
All cycles are counted if $A$ is injective on the period group.
In particular, if $\xi=dH+\phi^*\eta$ with $H$ rational on $X$ and
$\eta$ meromorphic on $B$, take $S$ to be the points of nonzero
residue of $\eta$. The bound holds for all cycles when $\delta>0$.
For $N>6$ this decomposition with equivariant $\phi$ suffices on
its own.

### 5.2. Real collars and two intersection estimates

**Proof.** Near each isolated cycle the divisor of $R$ is its smooth
plaque with multiplicity $Nm_C$ by (2.4) and (4.2). Locally
$R=t^{Nm_C}$ times a nonvanishing real analytic unit. The normalized
cover is unramified on this collar and splits into $N$ real-analytic
sheets over the real collar, with possibly complex values of $w$.
Indeed choose a consistent normal side and a fixed root of the sign
of the unit, taking positive roots of its absolute value. Changes of
oriented real defining coordinate have positive unit ratio, so these
choices agree on overlaps. Each lifted collar is fixed pointwise by
some $\sigma\tau$, $\sigma\in G$, and $\xi$ there is a constant phase
times a real closed form with pole order $m_C$. Its parallel periods
are nonzero by the monotone primitive argument of Section 4.3.

Resolve $\phi$. Identity (5.1) holds for any loop where $\xi$ is
regular and the map avoids $S$, since small perturbations can miss
the remaining proper complex algebraic sets while preserving homotopy
in that open set. A meridian at a general point of a component over
$S$ maps to a positive multiple of a puncture loop. Thus every such
component is polar for $\xi$. Conversely every divisorial zero of
$\xi$ maps to a point. Otherwise the normalization of this component
would map finitely onto $B$ and the pulled-back character would vanish
there, by (5.1) on the open subset where $\xi$ vanishes. After
deleting finitely many more values, this is a finite covering, so a
positive power of every loop lifts to a closed loop. This forces
$\chi=0$, since removing further points still permits representatives
of all the original homology classes.

In fact $\phi$ was already defined along the lifted real collars.
For $g\ge1$ every exceptional tree over a smooth base point maps to
one point by Riemann–Hurwitz. The map descends there by normality,
using the finite birational graph projection after contracting that
tree. For $g=0$ there are at least three punctures. Two distinct
puncture fibers through a base point would give different polar
branches there. This contradicts the flow-box description of a closed
meromorphic defining form on the unramified collar.

Assume there is a counted cycle. A parallel loop detecting it maps to
the fixed locus of the induced antiholomorphic involution on $B$.
Each nonempty component of such a locus is a circle by real local
coordinates and compactness. The image must cover a full circle
disjoint from $S$, since an arc in the punctured circle has zero
character. By continuity the same holds on the lifted cycle as the
parallel loops approach it. Equivariance gives coverage of such a
circle for each of its $N$ lifts, possibly for different involutions.
In particular the lifted field is not everywhere tangent to the fibers.

Write $D=p^*[\text{line}]$, let $F$ be a general fiber of $\phi$,
and put $n=D\cdot F>0$. Let $\mathcal P$ and $\mathcal Z$ denote
the pole and zero divisors of $\xi$. The homogeneous defining form
of degree $d+1$ before saturation is a regular twisted differential
with twist $\mathcal O(d+2)$. If $W$ is the effective zero divisor
of its differential pullback, taking the ratio with $\xi$ gives
$\mathcal Z-\mathcal P\sim W-(d+2)D$. The zero divisors of $\xi$
are vertical and $F$ is nef. Therefore
$$
                       \mathcal P\cdot F\le(d+2)n.         \tag{5.3}
$$

The degree-$d$ homogenizations of $Q,P$ together with a zero third
component give a section of $T_{\mathbb P^2}(d-1)$ by the Euler
sequence. It preserves the line at infinity. All affine branch curves
are invariant because they are polar for $\lambda$. Near the inverse
image of a general line the field thus lifts regularly with twist
$p^*\mathcal O(d-1)$. Indeed at a general point of a branch curve,
in coordinates $u=t^a$, the normal component divisible by $u$ lifts
to a component divisible by $t$. A general line avoids the finitely
many exceptional images of points and contracted curves.

In each local frame Cartan's formula gives zero Lie derivative of
$\xi$ along the lift. Its polar divisor is therefore invariant.
Over $S$ the pullback of a base parameter is a unit times a positive
power of a local equation of such a divisor. The lift preserves the
ideal of this power. Applying $d\phi$ to the lift gives a nonzero
section of $\phi^*(T_B(-S))\otimes p^*\mathcal O(d-1)$ regular near
the preimage of a general line. Restricting to that preimage, no
component of which is contained in the zero divisor for a general
line, and using $D^2=N$ gives
$$
                         \delta n\le N(d-1).               \tag{5.4}
$$

### 5.3. Sampling on the quotient curve

Let $k$ be the order of the image of $G$ on $B$ and $q:B\to B/G$
the cyclic quotient of degree $k$. This quotient is rational since
$q\phi$ descends to a dominant rational map from the plane, which
can be restricted to a general line. Its induced real locus is a
circle because it contains the image of a detected lift.

Let $b$ be the number of real branch values of $q$ having even
ramification index. Use the actual indices here, including at images
of marked points. Cut the real quotient circle at just these $b$
values. At a fixed real point over any other value, the restriction
of $q$ to the corresponding fixed circle is locally open. Indeed it is
a nonconstant real analytic germ of odd local degree. All the points
over a given value have the same complex ramification index since
$q$ is a group quotient. The image of a fixed circle is compact and
is therefore both open and closed inside each complementary interval
it meets, in the relative sense. Take one general sample per interval
or one sample on the uncut circle, avoiding all branch values and
the images of $S$. Use all $k$ preimages of each sample on $B$.

Every fixed circle under consideration contains at least one sample
preimage. If $b\ge2$, it contains at least two. A surjective projection
meets every sampled value. For a proper image, remove a missed point
of the quotient circle and regard the projection as a real-valued
function on a circle. Each attained regular sample then has at least
two distinct preimages, by the intermediate value theorem on the two
arcs between a minimum and a maximum. Thus the number of sample
preimages divided by the guaranteed number on each fixed circle is
at most $k\max(1,b/2)$.

Let $l$ count the union of the branch set and $q(S)$. At a value of
$q(S)$ set $e_i=\infty$, and otherwise use the ramification index.
Riemann–Hurwitz and invariance of $S$ give
$$
                  \frac{\delta}{k}=l-2-\sum_{i=1}^l\frac1{e_i}.
                                                             \tag{5.5}
$$
We claim $k\max(1,b/2)\le6\delta$. Positivity forces $l\ge3$.
For $l\ge5$ the right side of (5.5) is at least
$l/2-2\ge l/12$. For $l=4$ a marked value gives at least $1/2$.
Without markings, three indices equal to two force the fourth to
divide two by commutativity and the product relation for the local
monodromies. Positivity excludes this, so the lower bound is $1/3$.

For $l=3$, order the indices $a\le c\le f$. With a marked value,
positivity gives at least $1/6$. Without markings each index divides
the least common multiple of the other two. If $a\ge4$ we get at
least $1/4$. If $a=3$ then $c\ge4$, giving at least $1/6$. If $a=2$
and $c$ is even, then $f=c$ and positivity requires $c\ge6$. If
$a=2$ and $c$ is odd, commuting elements of coprime orders give
$f=2c$ and $c\ge5$. Both cases give at least $1/6$, which suffices
when $b\le2$.

If $l=b=3$, all actual indices are even. A marking gives at least
$1/4$ by positivity, since the two other finite indices cannot both
be two. With no marking only $(2,c,c)$ for even $c$ needs consideration.
The case $c=6$ is impossible. The local elements generate a cyclic
group of order six and the elements of orders two, six and six all
have nontrivial image in its quotient of order two, contradicting
the product relation. Thus $c\ge8$, giving at least $1/4$ as needed.

Choose all the samples away from vertical polar components, singular
fibers and exceptional intersection values. Each lift of a counted
cycle covers its fixed circle. Distinct sampled points on that circle
come from distinct points of the lift, each contributing at least
$m_C$ to the polar intersection. Disjointness, numerical equivalence
of fibers and (5.3)–(5.4) now give
$$
 N\sum_C m_C\le k\max(1,b/2)\,\mathcal P\cdot F
     \le6\delta(d+2)n\le6N(d+2)(d-1),
$$
which proves (5.2).

Finally suppose $\xi=dH+\phi^*\eta$. Integration of $\eta$ supplies
the character for $A$ the identity. Poles with zero residue require
no puncture. If the character is zero the parallel periods already
exclude cycles. Otherwise the puncture set is invariant, since
meridians above a point have nonzero period exactly at its nonzero
residues, and deck transformations and conjugation preserve nonvanishing.
A generator acting by $w\mapsto\zeta_Nw$ multiplies $\xi$ by
$\zeta_N^{-1}$. Thus its action on $\chi$ has order $N$. Pullback
on characters is injective by restriction to a general horizontal
curve and the lifting of powers of loops. If $\delta\le0$ the only
possibilities with nonzero character are a twice-punctured sphere
and an unpunctured elliptic curve. In the former case the action is
by a sign. In the latter a finite-order integral two-by-two matrix
has eigenvalue orders in $\{1,2,3,4,6\}$ by the degrees of cyclotomic
polynomials. For $N>6$ both possibilities are excluded. $\square$

## 6. Intersection estimates on a reduced surface

This section treats every covering order. We first bound the number
of cycles by a signed intersection number. We then eliminate the
residues of all exceptional components. In particular, the resulting
criterion for a quadratic bound allows arbitrarily large negative
residues on exceptional curves.

### 6.1. Divisors and genera

Assume that a limit cycle exists. A nonconstant rational first integral
would give a meromorphic transverse germ preserved by the return, and
hence contradict isolation as in Section 3.2. Let $e$ be the saturated
projective degree. There are at most
$$
                       M_e=2+e(e+1)/2
$$
irreducible invariant projective curves. Indeed given any $r$ such
curves with irreducible homogeneous equations $f_j$, the differentials
$\beta=\sum c_j\,d\log f_j$ with $\sum c_j\deg f_j=0$ descend to the
plane and form a space of dimension $r-1$ by residues. Invariance
cancels the simple denominators in $\Omega\wedge\beta$ at generic
points, giving a regular section of $\mathcal O(e-1)$. The kernel has
dimension at most one, since the ratio of independent closed defining
forms would be a nonconstant rational first integral. This proves the
claim by the dimension of the target.

Apply Seidenberg reduction to the saturated foliation on the complex
projective plane. We use only point blowups at singularities, with
conjugate centers treated together. A reduced singularity has a nonzero
eigenvalue and the ratio of the other eigenvalue to it is outside the
positive rationals. Invariant local branches are smooth, with at most
one along each eigenline. Indeed in diagonal coordinates along a
tangent eigenline write a primitive parametrization as $x=t^p$,
$y=\sum_{j>p}b_jt^j$. The first nonmultiple of $p$ with nonzero
coefficient in the tangency equation would require
$j\lambda_x=p\lambda_y$ by comparison at degree $p+j-1$.
Nonlinear terms at that degree only use earlier coefficients. Hence
$p=1$ by primitivity. The same comparison at the first differing
coefficient gives uniqueness. Blow up self-crossings of the invariant
components under consideration if necessary. These centers are still
singular and the new eigenvalue pairs
$(\lambda_x,\lambda_y-\lambda_x)$ and
$(\lambda_x-\lambda_y,\lambda_y)$ remain reduced. Thus the polar
components are smooth with simple normal crossings. All real cycles
persist unchanged near their regular points.

On the resulting surface $S$ let $H$ be the pullback of a line,
$E_i^*$ the total transforms of the exceptional curves, and $E_i$
their strict transforms. At step $i$ let $\nu_i$ be the order divided
out of the pulled-back defining form on saturation. It is at least
one at a singular center. With $\mathcal N$ the normal class and
$W$ the canonical class of the foliation, the blowup formulas give
$$
 \begin{aligned}
 \mathcal N&=(e+2)H-\sum_i\nu_i E_i^*,\\
 W=K_S+\mathcal N&=(e-1)H-\sum_i(\nu_i-1)E_i^*,\\
 W\cdot\mathcal N&=(e-1)(e+2)-\sum_i\nu_i(\nu_i-1).
 \end{aligned}                                             \tag{6.1}
$$
Here the intersection form in the total transform basis is diagonal
with entries $1,-1,\ldots,-1$.

Use the local saturated connection with the sign in (2.1). If
$p^*\omega=h\Omega_S$ in a frame on $S$, then the local connection
is $N^{-1}d\log(p^*R/h^N)$. Its residues $a_C$ are rational.
The scalar $h$ represents a rational section of the inverse normal
bundle, so $\sum a_C C\sim_{\mathbb Q}\mathcal N$. Put
$$
 D=\sum_{a_C\ge1} C,\qquad
 A=\sum_{a_C\ge1}(a_C-1)C,\qquad B=\sum_{a_C<1}a_C C.
$$
All nonzero terms are invariant by (2.4). We use
[Cousin, Lins Neto and Pereira, Theorem 3.14 and Lemma 6.3](https://arxiv.org/pdf/1604.05276).
The reduced projective foliation has a logarithmic structure of finite
linear monodromy and no rational first integral. Frame changes preserve
these hypotheses. With our residues the negatives of their normal
connection residues, the supports of $B$ and $D$ are disjoint, and
some $kW$ with $1\le k\le12$ has a nonzero section vanishing on the
support of $B$. Intersecting with $H$ gives $e\ge1$ and
$$
               \sum_{C\subset\operatorname{supp}B}
                       H\cdot C\le 12(e-1).                \tag{6.2}
$$

For an invariant smooth component $C$ of genus $g_C$, write $s_C$ for
the total order of the zeros of the induced tangent generator on it.
The defining form corresponds by contraction to a section of
$T_S\otimes\mathcal O(W)$, whose restriction is tangent to $C$ and
generically nonzero. Thus
$$
       W\cdot C=2g_C-2+s_C,\qquad
       \mathcal N\cdot C=C^2+s_C.                          \tag{6.3}
$$
For $C\subset D$, this yields $A\cdot C=s_C-(D-C)\cdot C\ge0$,
since each crossing forces a tangent zero. Other curves intersect
$A$ nonnegatively by effectivity. Thus $A$ is nef and $W\cdot A\ge0$.

No connected component of $D$ is entirely exceptional. Its intersection
matrix would be negative definite by (6.1), so nefness forces $A$
to vanish on that whole connected component. All its residues would
then be one. The component is a tree of rational curves. A sufficiently
small neighborhood retracts onto the tree, by plumbing normal disk
neighborhoods at the crossings, and avoids all other polar components.
On it the forms $\exp(-\int\lambda_S)\Omega_S$ are locally closed
meromorphic defining forms with simple poles. Integral residues give
single-valued local factors and changes of frame leave only constant
transitions. The neighborhood is simply connected, so after constant
rescalings these forms glue. Their meridian residues $r_i$ are nonzero
by saturation. Displace each curve $C_j$ slightly to a smooth oriented
surface transverse to the tree away from crossings. Stokes' theorem
after deleting small disks around intersections gives
$\sum_i r_i C_i\cdot C_j=0$ by the signed meridian integrals.
Negative definiteness excludes this nonzero kernel vector.

There are therefore at most $M_e$ connected components of $D$.
Counting each crossing twice in (6.3) gives
$W\cdot D\ge2\sum_{C\subset D}g_C-2M_e$. By (4.2) each limit
cycle lies on a nonexceptional component of $D$. Its carrier is real
by coincidence with its conjugate along an arc. Each lifted circle is
open and closed on the real normalization, so Harnack's inequality
bounds the number on that curve by $g_C+1$. It follows that
$$
 L(V)\le2M_e+\tfrac12 W\cdot D
       \le2M_e+\tfrac12\left((e-1)(e+2)
          -\sum_i\nu_i(\nu_i-1)-W\cdot B\right).           \tag{6.4}
$$

### 6.2. Eliminating the exceptional residues

Write $w=e-1$, $l=e+2$, $v_i=\nu_i-1$, and identify a class
$kH-\sum m_i E_i^*$ with the pair $(k,m)$. Use the usual positive
Euclidean dot product on multiplicity vectors. Let $I$ index the
strict exceptional curves in the support of $B$ and write
$\mathcal B$ for the nonexceptional components of its support.
For $i\in I$ define a row
$$
 f_i=\mathbf e_i-\sum_{j\succ i}\mathbf e_j ,
$$
where $j\succ i$ means that center $j$ lies on the then strict
transform of the exceptional curve created at $i$. Thus
$E_i=(0,-f_i)$. Let $F$ consist of these rows and put
$$
             M=FF^t,\qquad P=1-F^t M^{-1}F .
$$
For $I$ empty set $P=1$. For $C=(k_C,m_C^{\rm pl})\in\mathcal B$
put
$$
          \theta_C=wk_C-v\cdot Pm_C^{\rm pl}.
$$
Here $m_C^{\rm pl}$ records the successive curve multiplicities,
independently of any return map.

**Theorem 6.1.** The following estimate eliminates the exceptional
residue coefficients.
$$
 \begin{aligned}
 2L(V)&\le4M_e+wl-v\cdot P\nu-\sum_{C\in\mathcal B}a_C\theta_C,\\
 v\cdot P\nu&\ge0,\qquad
       2g_C-2\le\theta_C\le wk_C .
 \end{aligned}                                               \tag{6.5}
$$
Consequently, writing $x_+=\max(x,0)$, one has
$$
 L(V)\le 3M_e+\tfrac12wl+
       \tfrac12\sum_{C\in\mathcal B,\ a_C<0}|a_C|(\theta_C)_+ .
                                                               \tag{6.6}
$$
In particular the bound $3M_e+wl/2$ holds whenever every negative
nonexceptional component has $\theta_C\le0$. When $\mathcal B$ is
empty the bound improves to $2M_e+wl/2$.

**Proof.** The matrix $M$ is positive definite by independence of
the exceptional classes. Its off-diagonal entries are $-1$ along
edges of a forest and zero otherwise. Its inverse has nonnegative
entries, as follows by expanding the inverse of $t\,1-(t\,1-M)$
in a geometric series for $t$ larger than the maximal eigenvalue.
The class $\mathcal N-B=D+A$ is orthogonal to every $E_i$ in $I$.
Hence its multiplicity vector is precisely
$P(\nu-\sum_{C\in\mathcal B}a_C m_C^{\rm pl})$.
Pairing with $W$ in (6.4) proves the first line of (6.5).

To prove the sign, put $q=M^{-1}F\nu$ and extend $q$ by zero outside
$I$. By (6.3), $(F\nu)_i=E_i^2+s_{E_i}$, whence
$(F\nu+M\mathbf 1)_i=s_{E_i}-\operatorname{val}_I(i)\ge0$.
Here the valence counts neighbors in the chosen forest, each giving
a distinct tangent zero. Thus $q_i\ge-1$. Set $y=P\nu$. Then
$$
            y_i=\nu_i-q_i+\sum_{p:\ i\succ p} q_p .
$$
There are at most two parents. A negative $y_i$ with $\nu_i\ge2$
would require $q_i>0$. At any negative entry with $q_i>0$ the
identity $Fy=0$ forces a later $j\succ i$ with $y_j<0$.
The same formula at $j$ gives $q_j>0$ because $\nu_j\ge1$,
one parent has positive $q$ and the other contributes at worst $-1$.
Indefinite continuation contradicts finiteness. Thus $y_i\ge0$
whenever $v_i>0$, proving the asserted sign.

Fix $C\in\mathcal B$ and put $m=m_C^{\rm pl}$. The vector $Fm$
records intersections with the distinct curves $E_i$, so $Fm\ge0$.
Outside $I$, $Pm=m-F^t M^{-1}Fm$ is entrywise nonnegative. Inside
$I$ the same follows by descending induction on indices from
$FPm=0$. This gives the upper bound for $\theta_C$.

For the lower bound, put $u=M^{-1}Fv$. At each vertex touching $C$
we claim $u_i\ge-1$. Root its tree there. The right hand side of
the equation $Mu=Fv$ at a vertex with $b$ children is
$W\cdot E_i=s_{E_i}-2\ge b-1$, since its parent, or $C$ at the
root, provides another crossing. For any subtree solve the restricted
equations with the parent omitted, retaining the original right hand
side. Its root value is at least $-1/D_T$, where $D_T$ is the positive
integer determinant of that principal block. Indeed after eliminating
the child subtrees of determinants $D_j$, the pivot is
$D_T/\prod_j D_j$ by the determinant formula and the new right hand
side is at least $b-1-\sum_j 1/D_j$ by induction. The inequality
$$
       1-\prod_j(1/D_j)\le\sum_j(1-1/D_j)
$$
proves the claim, also for a leaf. Finally
$$
  \theta_C=W\cdot C+u^tFm
            \ge 2g_C-2+s_C-\sum_i(Fm)_i\ge 2g_C-2.
$$
This proves (6.5). Positive coefficients in $\mathcal B$ are less
than one, so their total possible loss in the first line is at most
$2M_e$. This gives (6.6). $\square$

### 6.3. An estimate independent of the residue magnitudes

The exceptional projection permits a further elimination. Retain just
the indices $J$ of negative nonexceptional residues. Write $k$ for
the column of their plane degrees, $T$ for the matrix of columns
$Pm_C^{\rm pl}$ with $C\in J$, and define
$$
             Z=T^tT-kk^t,\qquad \kappa=k^tZ^{-1}k .        \tag{6.7}
$$
Set $\kappa=0$ if $J$ is empty.

**Theorem 6.2.** For a field in the finite-cover case admitting a
limit cycle, $Z$ is positive definite when nonempty and
$$
            L(V)\le 3M_e+\tfrac12(e-1)(e+2)(1+\kappa).
                                                              \tag{6.8}
$$
In particular this is a quadratic bound, uniformly for all fields
with $\kappa$ bounded by any fixed constant. When $J$ is nonempty,
$$
       \kappa^{-1}
       =\min_{k^tb=1,\ b\ge0}\big(\|Tb\|^2-1\big).         \tag{6.9}
$$
Thus the test is a bound on the self-intersections of projected
curves of unit plane degree. It imposes no bound on $N$ or the
degree of the polar support.

**Proof.** The negative of the intersection matrix on the support of
$B$ is positive definite by
[Cousin, Lins Neto and Pereira, Lemma 6.4](https://arxiv.org/pdf/1604.05276),
under the reduced logarithmic hypotheses of Section 6.1. Its
off-diagonal entries are nonpositive. Eliminate its exceptional
block $M$ by the Schur complement. Equivalently replace each plane
component by the class
$$
           \bar C=C+\sum_{i\in I}(M^{-1}Fm_C^{\rm pl})_i E_i
                 =(k_C,Pm_C^{\rm pl}).
$$
These classes are orthogonal to $I$. The full projected negative
intersection matrix $Z^{\rm all}$ is positive definite and has
nonpositive off-diagonals, since $M^{-1}$ has nonnegative entries.
Its $J$ principal block is $Z$. Its inverse and that of every principal
block have nonnegative entries by the geometric series argument.

Write $b_C=-a_C>0$ on $J$ and let $a_+$ be the remaining column
of plane coefficients. Orthogonality of $D+A$ to all $\bar C$ gives
$$
                Zb=lk-T^t\nu+Z^{\rm all}_{J,+}a_+\le lk .
$$
The inequality uses entrywise nonnegativity of $T$, proved in
Section 6.2. Hence $k^tb\le l\kappa$. Substituting
$(\theta_C)_+\le wk_C$ in (6.6) gives (6.8). The unique minimizer
of $b^tZb$ on $k^tb=1$ is $Z^{-1}k/\kappa$, which is nonnegative.
On that hyperplane the objective is $\|Tb\|^2-1$, proving (6.9).
$\square$

One can keep the signs of the projected intersections. With
$h=wk-T^tv$, minimize $y^tZy/2-h^ty$ over $y\ge0$. Positive
definiteness gives a unique minimizer $u$. Coordinate variations give
$Zu\ge h$ and $u^tZu=u^th$. Hence the negative residues in (6.5)
contribute at most
$$
            h^tb\le u^tZb\le u^t(lk-T^t\nu).
$$
Set $r=k^tu$. The last expression is zero if $r=0$. Otherwise put
$x=Tu/r$ and $\Delta=\|x\|^2-1$. Since
$r^2\Delta=u^tZu=r(w-v\cdot x)>0$, (6.5) gives
$$
  2L(V)\le 6M_e+wl-v\cdot P\nu+
             \frac{(l-\nu\cdot x)(w-v\cdot x)}{\Delta}.
$$
In particular $L(V)\le 3M_e+wl/2$ if $\nu\cdot x\ge l$ or $r=0$.
A fixed lower bound $\Delta\ge\eta>0$ also suffices for a quadratic
estimate, since $x\ge0$ and the quotient is at most $wl/\eta$.

### 6.4. An explicit estimate from integral intersections

Here is a version that also allows arbitrarily long exceptional
trees. Among the connected blocks of $M$ take those meeting a member
of $J$, and write $D_I$ for the product of their determinants, with
empty product one. Put $n=|J|$ and $B_0=D_I\prod_{j\in J} k_j^2$.
For $n=1$ we have $\kappa\le B_0$. For $n\ge2$ we have
$$
              \kappa\le
                2n^2B_0(4n^3B_0)^{2^n-1}.                \tag{6.10}
$$
Thus bounded total plane degree of the negative components and bounded
$D_I$ suffice for quadratic growth of the upper bound. With $D_I$
alone bounded, (6.2) and (6.10) still give an explicit function
of the field degree by $n\le12(e-1)$ and
$\prod k_j^2\le4^{12(e-1)}$.

**Proof.** Put $K=\operatorname{diag}(k)$ and $U=K^{-1}ZK^{-1}$.
The off-diagonal entries lie in $[-1,0]$ by (6.7) and nonnegativity
of $T$. Each nonempty principal determinant is at least $1/B_0$.
Before scaling, the determinant is the positive integer determinant
of the corresponding joint negative intersection matrix with the
attached exceptional blocks, divided by $D_I$. Blocks disjoint from
the chosen plane curves cancel. This proves the assertion for $n=1$.

Order the diagonal entries increasingly. Starting with an empty
prefix and $p=1$, include the next entry $g$ while
$g\le n+2n^3 B_0p+1$, replacing $p$ by $p\max(1,g)$. Each replacement
is at most $4n^3 B_0p^2$ in terms of the old value. The final product
satisfies $p\le(4n^3 B_0)^{2^n-1}$. The inverse of a nonempty prefix
block has norm at most its trace, at most $nB_0p$ by the principal
determinant bound and Hadamard's inequality on diagonal cofactors.
The final tail block, when present, has least eigenvalue at least
$2n^3B_0p+1$ by the row sums. The cross block has norm at most $n$.
For coordinates $y,z$ in the two blocks use
$$
       2n\|y\|\|z\|\le \frac{\|y\|^2}{2nB_0p}
                              +2n^3B_0p\|z\|^2 .
$$
It follows that $U$ dominates the identity times $1/(2nB_0p)$,
also when one block is empty. Since $\kappa=\mathbf1^tU^{-1}\mathbf1$,
this proves (6.10). $\square$

### 6.5. Winding and intersections for a rational inverse integrating factor

For $N=1$ we count real ovals by winding on their normalizations
and by intersections with a plane curve of degree at most $d-1$.

**Lemma 6.3.** On a reduction as in Section 6.1, the total number
of incidences of final singularities with strict transforms of
distinct invariant plane curves is at most $2(e^2+e+1)$. An incidence
is counted once per incident curve.

**Proof.** The local length $\mu$ is the colength of the two
coefficients of a saturated tangent generator. On a smooth
intermediate surface $Y$ the total length is the top Chern number
of $T_Y\otimes\mathcal O(W_Y)$, namely
$c_2(Y)+W_Y\cdot(W_Y-K_Y)$, since the two coefficients form a
regular sequence at an isolated zero. Initially it equals $e^2+e+1$.
A point blowup raises $c_2$ by one. By (6.1) the sum of the lengths
immediately over a center is therefore
$$
                           \mu+1-\nu(\nu-1).              \tag{6.11}
$$
A terminal singularity contributes at most two incidences by the
branch description in Section 6.1. We prove inductively that the
subtree over any center contributes at most $2\mu$. For $\nu\ge2$
this follows at once from (6.11).

At a point with a nonzero eigenvalue a sharper bound is $2-j$, where
$j$ counts invariant exceptional curves through the point. This holds
at the terminal stage by the same branch description. A nonzero
scalar linear part gives a regular foliation on the new exceptional.
Otherwise that exceptional is invariant and the singular points on it
correspond to eigenlines. At an eigenline of eigenvalue $a$ with
other eigenvalue $b$, substitution $y=xt$ in adapted coordinates
gives eigenvalues $a,b-a$. At least one is nonzero. The old invariant
exceptional curves have distinct tangent directions, each passing
through the corresponding new singular point. Each new point also
uses one direction for the new exceptional. Thus the bounds at the
children sum to at most $2-j$.

The only remaining case $\nu=1$ has nonzero nilpotent linear part,
since the exceptional factor order is at least the order of the field.
Write the generator as $(y+O(2),a x^2+bxy+cy^2+O(3))$. In $y=xt$
the unique child has generator
$(xt+O(x^2),a x-t^2+O(xt,x^2))$ and length $\mu+1$.
If $a=0$ the next blowup has $\nu\ge2$, giving combined length at
most $\mu$. If $a\ne0$ then $\mu=2$ by elimination of $y$.
The next blowup $x=ts$ gives one point with leading part
$(t(as-t),s(2t-as))$ in $(t,s)$. Both axes are invariant exceptional
curves. The next direction polynomial $ts(3t-2as)$ has three simple
directions, hence each child has a nonzero eigenvalue. The two axis
directions contribute zero by the sharper bound and the third at
most one. These intermediate blowups are forced by nonreduction.
This proves the induction and the lemma. $\square$

For (4.3) choose a rational basis of the imaginary residue span,
rescaling its elements $\rho_i$ to write
$\operatorname{Im}c_j=\sum_i \rho_i n_{ij}$ with integral $n_{ij}$.
Let $F_i=\prod_j f_j^{n_{ij}}$. Consider the real irreducible affine
polar carriers $C$ of $\xi$ that remain irreducible over $\mathbb C$,
and use their smooth projective normalizations. Define
$$
 b_{CP}=\big(\operatorname{ord}_P(F_i|_C)\big)_i,\qquad
 S_C=\{P:b_{CP}\ne0\}.
$$
The functions are nonzero on the generic point of $C$ since its
residue is real. On the punctured normalization let $\Lambda_C$ be
the subgroup of integer vectors of winding numbers of the $F_i$
on closed paths. Choose any Euclidean norm for each $C$, and let
$l_C$ be the shortest nonzero length in $\Lambda_C\cap 2\mathbb Z^r$,
where $r$ is the number of basis elements. When the subgroup is
zero take the corresponding bound to be zero.

**Theorem 6.4.** In the rational inverse integrating factor case,
$$
 \sum_C|S_C|\le2(e^2+e+1),\qquad
 L(V)\le \sum_C\min\left\{g_C+1,
          \frac{1}{2l_C}\sum_{P\in S_C}\|b_{CP}\|\right\}. \tag{6.12}
$$
In particular $L(V)\le K(e^2+e+1)$ when the nonzero order vectors
have length at most $K l_C$ on each carrier.

**Proof.** On every divisor the imaginary residue is the corresponding
integer combination of the $\rho_i$, since these orders are additive
under pullback. Thus every divisor of an $F_i$ is polar for $\xi$.
A point of $S_C$ is an invariant crossing, counted by Lemma 6.3.
At a regular real point a nonreal polar branch would share its
invariant plaque with its conjugate and hence coincide with it,
contradicting a nonreal residue. Each $F_i$ is therefore a unit near
the real cycle and maps it to the unit circle by conjugate pairing.
Every oval that is a limit cycle has nonzero winding vector $w_O$
by the parallel period argument of Section 4.3. The winding of
each coordinate is even because conjugate factors occur with opposite
integer exponents and opposite windings.

For every integral vector $a$, the degree of the meromorphic
function $\prod_i(F_i|_C)^{a_i}$ is half the sum of the absolute
orders. Counting preimages of a general value on the unit circle
gives
$$
              \sum_O |a\cdot w_O|
                     \le\tfrac12\sum_P|a\cdot b_{CP}| .
$$
The assertion includes the constant case. Homogeneity and continuity
extend it to all real vectors. Average over a centered Gaussian
whose covariance matrix defines the chosen squared norm. The expected
absolute projection of any vector is $\sqrt{2/\pi}$ times its norm.
Each oval on the left contributes at least $l_C$ after canceling the
common factor. Together with Harnack's bound this proves (6.12).
$\square$

**Corollary 6.5.** Write $U_C$ for the minimum in (6.12). Let $f_C$ be real equations
of these carriers, with pole orders $m_C$ and residues $c_C$ of $\xi$.
Choose $\lambda_C>0$ such that
$$
                 p=\sum_C\lambda_C V(f_C)/f_C\ne0.
$$
Invariance makes each cofactor polynomial of degree at most $d-1$.
A zero cofactor would give a first integral, so such weights exist
whenever there is a cycle. Let $q$ be the real squarefree product
of the noninvariant factors of $p$, $k=\deg q$, and $Q'$ the strict
transform of its projective zero set, empty if $k=0$. Put
$$
 G=2d^2-d,\quad E=2k(k+d-1)+2k(k-1),\quad
 T_C=\min\{U_C,Q'\cdot C'/2\},
$$
where $C'$ denotes the strict transform. Then
$$
\begin{aligned}
 L(V)&\le G+E+\sum_C T_C,\\
 L(V)&\le G+E+2\sum_{m_C>1}T_C
          +2\min_{\epsilon=\pm1}\sum_{m_C=1,\ \epsilon c_C>0}T_C .
\end{aligned}                                                \tag{6.13}
$$

**Proof.** Apply Theorem 1.1 to a finite selection. Group annuli
are disjoint by their distinct records of enclosed marks. In each
annulus insert all intermediate periodic orbits. Each is essential
by the index theorem, so crosses the common section. Its mark is
fixed by the increasing return. Analyticity and isolation at the endpoints give finitely many
fixed points, each isolated. The return argument of Section 3.4
makes the corresponding orbits limit cycles. No invariant algebraic
curve meets the open gap between consecutive cycles. Its real locus there would consist of compact leaves,
since in a flow box an invariant germ is a single plaque and at
either boundary it must coincide locally with that boundary.
This applies also to zeros and poles of $\xi$, so $R$ is a unit
on the open gap. On the transverse interval $\xi$ has constant
nonzero sign there. At adjacent simple poles this forces opposite
residues, by the local expressions $c_C\,dt/t+O(1)\,dt$.

For $A\lambda_C>m_C$ on every carrier the density
$\delta=\prod_C|f_C|^{A\lambda_C}/|R|$ tends uniformly to zero at
both boundaries by (4.2). Since $V(\log|R|)=\operatorname{div}V$,
$$
                    \operatorname{div}(\delta V)=A\delta p .
$$
Integrate after removing thin collars. The boundary flux tends to
zero, so $p$ takes both signs in the gap. Thus $q$ has an interior zero.

Cut the lists at gaps whose closure meets $q=Vq=0$ or
$q=\partial_a q=0$ for a generic constant direction $a$. Both pairs
are coprime by construction. Bézout gives at most $E$ cuts since a
point lies in at most two gap closures. On every other closed gap
$q=0$ consists of smooth arcs transverse to the flow. A circle would
have an extremum of the projection onto the line normal to $a$,
forcing $\partial_a q=0$. An arc cannot return
to one boundary by the crossing argument of Theorem 1.1. Thus each
boundary has a hit, and has at least two since all hits are simple.
These intersections survive all blowups at singularities.

At most $G+E$ blocks remain. Each cycle in a nonsingleton block uses
at least two distinct intersections on its carrier $C$. The number
on $C$ is also at most $U_C$ by (6.12). This gives the first bound. In a block with $h$ higher
poles the simple poles form at most $h+1$ alternating runs. For
either sign each run has length at most one plus twice its number of
entries of that sign. Count a singleton once, sum over the other blocks
and minimize over the sign to obtain the second bound. $\square$

For simple cycles the same gaps give a quadratic estimate directly
in the plane. Suppose $N=1$, all limit cycles have order one and
$\operatorname{Im}c_j\in\rho\mathbb Z$ for a common real $\rho\ne0$.
Using only the real simple carriers above, set
$$
 p=\sum_{m_C=1}|c_C/\rho|\,V(f_C)/f_C,\quad
 U_1=Q^2+P^2,\quad D_0=QV(P)-PV(Q).
$$
If $|p|U_1\le K_0|D_0|$ on the cycles, then
$$
                     L(V)\le2d^2-d+K_0d(3d-1).               \tag{6.14}
$$

Indeed on an annulus of the preceding proof every parallel period
$\Pi$ has the same value for a common orientation, by winding of
the conjugate quotients, which are units throughout. Even winding
gives $|\Pi|\ge4\pi|\rho|$. At each end the log multiplier equals
$-\Pi/c_C$. Subtract $c_C d\log f_C$ from $\xi$ and integrate along
a nearby return leg. The regular remainder tends in integral to
$\Pi$, while the log increment tends to the log multiplier because
$f_C$ vanishes simply. All other cofactors integrate to zero there.
Opposite residues therefore make the two flow-time integrals of
$p$ at the boundaries differ by at least $8\pi$ in absolute value.

Put $d\theta=(Q\,dP-P\,dQ)/U_1$ and clip
$h_\epsilon=pU_1D_0/(D_0^2+\epsilon)$ to $[-K_0,K_0]$. The clipped
multiple of $d\theta$ evaluated on $V$ tends to $p$ at the boundaries,
including $D_0=0$, and is bounded by $|p|$. By Stokes the sum of
absolute boundary differences is bounded by the lower limit of the integral
of the absolute Jacobian of $(\theta,h_\epsilon)$ on the unclipped
range over the disjoint gaps. Clipping follows by smooth approximation
with slopes bounded by one. A regular value $(\phi,t)$ has at most
$2d(3d-1)$ preimages by Bézout on
$$
 P\cos\phi-Q\sin\phi=0,\qquad pU_1D_0-t(D_0^2+\epsilon)=0 .
$$
Common components contain no regular hits by gradient independence.
Integration over a range of area $4\pi K_0$ bounds the sum by
$8\pi K_0d(3d-1)$. Divide by $8\pi$ and add one per group.

### 6.6. Higher poles and simple components

A complement to the signed estimate counts nonhyperbolic cycles using
only the positive part $A$ of the excess residues. Put
$D_{+}=\operatorname{supp}A$ with its reduced structure,
$D_1=D-D_{+}$, $b_C=a_C-1$ on $D$, and $T_1=A\cdot D_1$.

**Proposition 6.6.** With $\mu=e^2+e+1$,
$$
 \begin{aligned}
 A^2&=0,\qquad \mathcal N\cdot A=T_1\le 2\mu,\\
 \sum_{C\subset D_{+}} b_C(2g_C-2)_+&\le(W\cdot A-T_1)_+,\\
 \#\{O:m_O>1\}&\le2M_e+\tfrac12(W\cdot A-T_1)_+ .
 \end{aligned}                                                   \tag{6.15}
$$

**Proof.** Locally take branches of the defining differential. On
$x=0$ with $b_C>0$, away from crossings, write it as
$x^{-a_C}(f\,dx+xg\,dy)$. Closedness gives $f_y(0,y)=-b_Cg(0,y)$.
At a singular point the eigenvalues would be $g(0,0),b_Cg(0,0)$,
contrary to reduction. At a crossing with $E=\{y=0\}$ the form and
its closedness equation are
$$
 x^{-b_C}y^{-b_E}(f\,dx/x+g\,dy/y),\qquad
 (x\partial_x-b_C)g=(y\partial_y-b_E)f .
$$
At the origin $b_Cg=b_E f$ and $f\ne0$, since otherwise both
eigenvalues vanish. The induced tangent zero on $C$ is simple, so
(6.3) gives $A\cdot C=0$. Summing with weights $b_C$ gives
$A^2=0$ and $\mathcal N\cdot A=D_1\cdot A$ by disjointness from $B$.
When $b_E=0$, saturation forces $g(x,0)\not\equiv0$, whence
$g(x,0)=c x^{b_C}$ with $c\ne0$ and $b_C$ a positive integer.
The colength of $(xg,yf)$ is $1+b_C$.

To bound the sum of these excess lengths, let $s$ be the number of
blowups and $s_0\le\mu$ the number of original centers. The total
final length is $\mu+s-\sum_i\nu_i(\nu_i-1)$ by (6.11).
The exceptional forest has $s-s_0$ edges. A noninvariant exceptional
curve has $\mathcal N\cdot E_i=\nu_i-\sum_{j\succ i}\nu_j\ge2$
by restricting the defining form to that rational curve. Its valence
is at most $\nu_i$, counting at most two parents. Delete all such
vertices. Each surviving edge forces a distinct singular point.
Subtracting at least one per surviving edge bounds total length in
excess of one per singularity by $\mu+s_0\le2\mu$, since
$\nu_i(\nu_i-1)\ge\nu_i$ on the deleted vertices. This bounds $T_1$.

On a connected component of $D_{+}$ let $A_0$ be its weighted divisor.
The negative intersection matrix kills its positive weight vector.
Scaling rows and columns by the weights gives a connected graph
Laplacian with edge weights $b_i b_j$, so proper principal blocks
are positive definite. By adjunction
$$
              K_S\cdot A_0=\sum_i b_i f_i,\qquad
              f_i=2g_i-2+\operatorname{val}(i),
$$
with valence in this graph, counting multiplicities. Retain the
positive-genus vertices if there are any. On each connected omitted
block with principal matrix $Q$, an attachment vertex $r$ satisfies
$(Q^{-1}f)_r\ge-1/\det Q$. Indeed for internal valencies $d_i$ the
right hand side has $f_i\ge d_i-2+\mathbf1_{i=r}$. Delete $r$
and eliminate its child blocks, with determinants $D_j$ and $k_j$
edges to $r$. Each adjacent vertex qualifies in turn. Induction gives
a transformed right hand side at least
$-1+\sum_j k_j(1-1/D_j)\ge-1/\prod_j D_j$.
The pivot is $\det Q/\prod_jD_j$, proving the assertion including
the singleton case.

Now $Qb_{\rm omitted}$ records the sums of retained weights across
the attaching edges. Pairing it with $Q^{-1}f$ bounds the possible
loss by the retained valence terms. Thus
$K_S\cdot A_0\ge\sum_{g_i\ge1}b_i(2g_i-2)$.
If any block has positive genus, the others also have nonnegative
$K_S$ intersection. Indeed their orthogonal isotropic classes are
positively proportional by Hodge index, by taking a combination
orthogonal to an ample class. If none does, the positive-part
inequality is immediate. Since $K_S\cdot A=W\cdot A-T_1$, this
proves the second line. The last follows by Harnack on at most $M_e$
plane carriers with $b_C=m_O-1\ge1$. $\square$

## 7. Periods and the least covering order

We separate the logarithmic and compact parts of the period class.
Theorem 7.1 allows the two parts to come from different curves.
Theorem 7.2 shows that a single curve is forced above an explicit
threshold for the least covering order. Theorem 7.3 gives a finite
bound at a smaller threshold by counting integral periods directly.

### 7.1. Splitting the period class

Keep the reduced surface $S$ and the divisors $D,A,B$ of Section 6.
Take the equivariant smooth cover $\pi:X\to S$ of Section 5, resolving
also the polar support $P_0$ of $\xi$ to simple normal crossings,
away from the regular real collars. Use the minimal order $N\ge1$.
Let $\sigma$ generate the deck group, with
$\sigma^*\xi=\chi\xi$ for a primitive $N$-th root $\chi$.
Put $U=X\setminus P_0$. We use the degree-one decomposition
$$
 H^1(U,\mathbb C)=H^0(X,\Omega^1_X(\log P_0))
                         \oplus\overline{H^0(X,\Omega^1_X)}.
                                                              \tag{7.1}
$$
Here forms are identified with their period classes and the bar
conjugates the periods on integral chains. Indeed, the logarithmic
de Rham theorem and first-page degeneration for a smooth projective
variety with simple normal crossing boundary give closedness,
injectivity and codimension $h^1(X,\mathcal O_X)$ for the first
summand. See [Deligne, Théorie de Hodge II, Section 3.2](https://www.numdam.org/article/PMIHES_1971__40__5_0.pdf).
A logarithmic class in the second summand has zero meridian periods
and hence is holomorphic across the boundary. Compact Hodge
decomposition then makes the intersection zero, since restriction
of compact first cohomology to $U$ is injective by perturbing loops.

Write
$$
 [\xi]=[b]+\overline{[c]},\qquad
 \overline{[\xi]}=[b']+\overline{[c']},\qquad
 u=c',\quad v=c,\quad \ell=b-c',\quad \ell^\vee=b'-c.
$$
The two equalities are the unique splittings (7.1). Thus
$$
 [\xi]=[\ell]+[u]+\overline{[v]},\qquad
 [\ell^\vee]=\overline{[\ell]}.                             \tag{7.2}
$$
The forms $u,v$ are compact holomorphic. The characters of $\ell,u$
are $\chi$, those of $\ell^\vee,v$ are $\chi^{-1}$. All four satisfy
$\tau^*\bar z=z$ as differential forms, by the uniqueness of the
splittings and the corresponding property of $\xi$. The only poles
of the logarithmic pair have nonzero residues of $\xi$, as is seen
by integrating on meridians.

A pencil for a nonzero closed form $z$ means a nonconstant rational
function $f$ on $X$ with $df\wedge z=0$. For $N>2$ the two nonzero forms of an
opposite pair have different characters, so
proportionality over the rational functions implies the ratio is a
nonconstant first integral by closedness.

**Theorem 7.1.** Suppose $N>6$ and the following two tests hold.

* $\ell\wedge\ell^\vee=0$.
* Either $u=v=0$, or the nonzero members of $u,v$ have a pencil.
  The pencil condition holds automatically if any primitive character
  and its inverse both occur among the compact holomorphic differentials.

Then
$$
                     \sum_C m_C\le12(e-1)(e+2).             \tag{7.3}
$$
If one of the two parts in (7.2) vanishes, the factor $12$ improves
to $6$. With just one test, the corresponding $6(e-1)(e+2)$ bound
applies to all cycles detected by that part, meaning a nonzero
individual period on a lifted parallel loop.

### 7.2. Fibers detecting a single differential

For every $N$, all four forms restrict to zero on the normalizations of the
curves over $\operatorname{supp} B$. In a saturated frame near that
support, $\xi$ is the pullback of $\Omega_S$ multiplied by a unit
and the factors $\prod x_i^{-a_i}$ on the cover, for local polar
equations $x_i=0$. All $a_i<1$ there by separation. Invariance makes
$\Omega_S/\prod x_i$ logarithmic, since in crossing coordinates each
coefficient is divisible by the opposite coordinate. Along any
divisor above the support the scalar multiplying that log form has
positive integral order $\sum_i(1-a_i)\operatorname{ord}(x_i)$.
This removes its possible logarithmic pole and kills its tangential
restriction. Thus $\xi$ is regular near these curves and restricts
to zero. Restrict both splittings to the compact normalizations.
The terms are holomorphic and conjugate holomorphic there, so vanish
separately by compact Hodge decomposition. The same facts hold
after further blowups.

Assume now $N>6$. Take a nonzero $z$ among these forms with a pencil. Resolve the map
and take connected fibers $p:X\to Y$. Their function field on the
base is the full field of first integrals for $z$, since any such
function is constant on the general connected fiber. Writing $z$ as
a rational multiple of $df$, closedness shows that the multiple
also descends. Thus $z=p^*\eta$ for a meromorphic differential on $Y$.
The full field is preserved by the deck group and by the real
structure, giving the required equivariance. A pole of order $a$ of
$\eta$ pulls back on a component of multiplicity $j$ to order
$1+j(a-1)$. Hence all poles are simple and all their fibers are
polar for $z$. Let $h=2g(Y)-2+\#\{\text{poles of }\eta\}$.
The character of $z$ makes the action on $Y$ faithful. The two
possibilities for a zero-free differential give character order
at most six, as in Section 5.3. Thus $h>0$.

Let $q:Y\to Y/G$ be the quotient. It has degree $N$ and rational
target because the target is dominated by the plane. Write $f_0$
for the descended map on $S$, $f_0\pi=qp$, and $F$ for the closure
of a general fiber of $f_0$ with plane degree $n=H\cdot F$.
We have
$$
             F\cdot(D+A)\le(e+2)n,\qquad nh\le N(e-1).
                                                             \tag{7.4}
$$
Indeed $p$ contracts all curves above the support of $B$, since a
nonconstant map of curves pulls a nonzero differential back
nontrivially. The proper image of a general union of fibers
$p^{-1}(q^{-1}(a))$ therefore misses $B$ and contains the closed
member $F_a$. Thus $F\cdot B=0$ and
$F\cdot(D+A)=F\cdot\mathcal N\le(e+2)n$ by (6.1) and movability.

For the second inequality lift a local tangent generator of the
saturated foliation. As in Section 5.2, the lift is regular and
tangent to the logarithmic poles near the inverse image of a general
plane line. The branch divisors are invariant and saturation changes
residues by integers. Contraction of $z$ with this generator is a
section of $\pi^*W$ there, nonzero since otherwise $f_0$ is a rational
first integral of the original field. Its zeros on the preimage
of a general line have total degree $N(e-1)$. On that preimage $p$
has degree $n$, since $qp$ has degree $Nn$. Every zero of $\eta$
contributes at least its full pullback to the contraction zeros.
The degree of the zero divisor of $\eta$ is $h$, giving (7.4).

For a cycle with nonzero $z$ period on a lifted parallel loop,
$p$ is defined at the collar by the same argument as in Section 5.2.
For a rational target, three distinct pole fibers would have to pass
through a base point whereas only the central plaque can be polar.
For a target of positive genus the exceptional tree contracts.
The projected loop covers a fixed circle, and so does the lifted
cycle. Use the quotient samples of Section 5.3. If the number of
even real branch values is $b_0$, each cycle contributes at least
$m_C$ at a sampled fiber of $f_0$, with two contributions if
$b_0\ge2$. For the latter assertion one must account for possible
identification of distinct lifts. Each sheet maps bijectively to the
original real collar, and the two points are chosen on a single
lifted cycle, so they remain distinct in the plane. The quotient
map descends regularly there since the cover is locally unramified.
By (7.4) and $N\max(1,b_0/2)\le6h$ this gives
$$
 \sum_{C\ {\rm detected}} m_C
       \le \max(1,b_0/2)(e+2)n\le 6(e-1)(e+2).
$$

### 7.3. Opposite characters

For $\ell\ne0$ the first test of Theorem 7.1 is equivalent to
the existence of a pencil for $\ell$. Vanishing of the wedge gives
the pencil by taking the ratio. Conversely write $\ell=p^*\eta$ as
in Section 7.2. Split $\overline{[\eta]}$ by (7.1) on the curve
punctured at its poles. Every component above a pole is polar for
$\ell$, so this splitting pulls back on the complement of the total
transform of $P_0$. By uniqueness and (7.2) its logarithmic summand
pulls back to $\ell^\vee$. Thus the wedge vanishes. Conjugacy of
periods lets one differential detect both. In fact for any $N$,
if $\ell,\ell^\vee$ are linearly independent and their wedge is zero,
the bound $6(e-1)(e+2)$ holds for cycles detected by $\ell$. The
ratio gives the same pencil, and the two descended forms have the
same nonempty pole set. Thus $h>0$ even at small orders, since on
a sphere with two prescribed simple poles the space of logarithmic
differentials has dimension one. This is the only use of $N>6$ in
the sampling proof of Section 7.2.

For compact holomorphic forms of opposite
primitive characters, the wedge always vanishes. Indeed the invariant
wedge descends to a meromorphic two-form on the rational surface.
An order $a$ downstairs gives order $j(a+1)-1$ above a divisor of
ramification index $j$. A pole cannot disappear, so the descended
form is holomorphic and vanishes by rationality.

If both opposite compact eigenspaces occur, wedging every member
of either with a fixed nonzero member of the other shows that they
have the same pencil. To see that this also works for other primitive
characters, take the common connected-fiber map $p$. By closedness
both eigenspaces descend to compact holomorphic forms on the curve.
By compact Hodge decomposition the corresponding full first cohomology
eigenspace, including the conjugates from the opposite character,
belongs to $p^*H^1(Y,\mathbb C)$. This subspace is defined over the
rationals and is deck stable. In the quotient the absence of one
primitive eigenvalue implies the absence of all, by irreducibility
of the cyclotomic polynomial. Pullback respects Hodge types, so all
primitive compact holomorphic forms come from $Y$. If only one of
$u,v$ is nonzero and no opposite pair is available, its own pencil
suffices under the second test. For a common compact pencil the
sample values work simultaneously, as the pole sets are empty.
Every isolated cycle has nonzero parallel period for $\xi$, so (7.2)
and the two separate counts prove Theorem 7.1. $\square$

### 7.4. A threshold depending only on degree

We now remove both period tests at sufficiently large covering order.
Write $w=e-1$, $l=e+2$ as in Section 6, distinguishing $w$ here from
the root coordinate in Section 5. For integers $b\ge2$ put
$$
 \begin{aligned}
 R_b&=b+2\cdot 3^{8b^6}, & M_b&=b!R_b^b,\\
 \mathcal T(b)&=\max\{6,M_b!\,(2bR_b)^b,2b^4\},\\
 q_e&=2(e^2+e+1)+2, & a_e&=wq_e(q_e+1)/2,\\
 b_e&=2+28w+a_e, & N_*(e)&=\mathcal T(b_e).
 \end{aligned}                                                   \tag{7.5}
$$
As in Section 6, assume a cycle exists, so $e\ge1$. We use the least
possible $N$. Indeed two solutions $N_i^{-1}d\log R_i$ of (2.1)
differ by a rational multiple of $\omega$. Clearing denominators
makes the difference $d\log f$ for a rational $f$, necessarily
constant by the absence of a rational first integral. Thus the
reduced denominator is intrinsic.

**Theorem 7.2.** If $N>N_*(e)$, all the periods in (7.2) come
from one equivariant map to a curve. Every limit cycle has return
order at least two, and
$$
            2L(V)\le\sum_O m_O\le6(e-1)(e+2).                 \tag{7.6}
$$
Here $O$ denotes a geometric limit cycle. No bound on the degree of $R$
or on the orders of its zeros or poles is imposed.

We first bound the part of the polar divisor needed to represent
periods. In the following argument the splitting (7.2) and the
restriction to curves over $B$ are used for every $N\ge1$.
Let $r_J$ be the residue of $\xi$ along a prime divisor $J$ on the
smooth cover, zero except on the boundary. Let $t$ be the dimension
over $\mathbb Q$ of the span of these numbers. Write $a$ for the sum
of the degrees of the distinct complex projective plane curves having
nonzero residue on a dominating lift. Higher poles can have zero
residue. We shall prove
$$
 \deg\Delta_{\rm br}\le16w,\qquad
       t\ge q_e\ \Longrightarrow\ a\le a_e,\qquad
       r\ne0\ \Longrightarrow\ \varphi(N)\mid t ,             \tag{7.7}
$$
where $\Delta_{\rm br}$ is the reduced branch curve in the plane
and $\varphi$ is Euler's totient.

For a real vector $z$ of meridian integrals satisfying
$\sum_J z_J[J]=0$ in $H^2(X,\mathbb R)$, there is a unique logarithmic
differential $\gamma_z$ with these integrals and real periods.
Indeed the image of the meridian map on open first cohomology is
the kernel of this divisor class map. This is the exact sequence of
the pair, after removing the crossing points and applying the normal
disk Thom isomorphism. Removing finitely many points preserves degrees
one and two. Split a real class lifting $z$ by (7.1) as
$[b]+\overline{[c]}$. On every loop $\operatorname{Im}\int b=
\operatorname{Im}\int c$, so $\gamma_z=b-c$ has real periods.
Since $c$ is compact holomorphic, its meridian integrals are zero. A compact holomorphic form
with real periods vanishes by Hodge decomposition, giving uniqueness.
Extend this construction complex linearly. Then
$\overline{[\gamma_z]}=[\gamma_{\bar z}]$ and
$\ell=\gamma_{2\pi i r}$ by (7.2). Indeed their difference
is compact holomorphic and its conjugate class is also represented
by a compact holomorphic form, hence both vanish. These descriptions are compatible
with blowups, since meridian values added at a crossing are sums of
the two old values.

### 7.5. Controlling the complex residue support

Let $E$ be the smallest rational subspace of the meridian
coordinate space whose complexification contains
$r$ (equivalently impose all rational relations among its entries).
It has dimension $t$ and is contained in the kernel of the divisor
class map. The deck permutation preserves $E$ and is annihilated there
by the cyclotomic polynomial $\Phi_N$, since this holds on $r$ and is
a rational linear condition. This proves the divisibility in (7.7).

Contract $\gamma_z$ for $z\in E_{\mathbb C}$, or a compact holomorphic
one-form, with a lifted saturated generator $T$ of the plane foliation.
Over a general line these are regular sections of the pullback of
$\mathcal O(w)$ by Section 7.2. The contraction kernel on closed
rational one-forms has dimension at most one. Indeed a form in it equals $f\xi$
for a rational function on $X$, and closedness implies $Tf=0$.
The coefficients of the polynomial with roots the deck translates
of $f$ are first integrals downstairs, hence constants. Thus $f$
is constant.

Each nonzero residue forces trivial stabilizer of its divisor,
since the character of $\xi$ is faithful and a stabilizer preserves
the residue. The $N$ translates exhaust the degree of the cover.
Thus above the strict transform $C\subset D$ of a plane curve counted
in $a$ there are $N$ unramified degree-one lifts. None meets
a fractional branch on $S$. In fact at a crossing, after removing
the integral exponent on $C$, the normalized cover takes a root
of the neighboring coordinate of order its denominator. This
would give nontrivial local monodromy along $C$. Use the model
unchanged over these split curves. For one lift $Y$, let $j_C$ be
the rank on $E$ of the coordinates at $Y$ and its neighbors. The
rank is independent of the lift. Every neighbor with nonzero
coordinate lies over a crossing with another component of $D$.
Such a crossing is singular and supplies one incidence on $C$.
Thus by Lemma 6.3, with $\mu=e^2+e+1$,
$$
       1\le j_C\le 1+2\mu,\qquad \sum_C(j_C-1)\le2\mu .
$$
A vector annihilated by these coordinates gives a differential
restricting to zero on $Y$. For a real vector the restriction is
holomorphic and has real periods, by pushing loops slightly off $Y$.
Complex linearity gives the general case.

For $1\le p\le t$, write $\delta_C$ for plane degree. Then
$$
         \sum_{C}(p-j_C)_+\delta_C\le w p(p+1)/2,             \tag{7.8}
$$
summing over the components counted in $a$. Choose any $p$-dimensional
space in $E_{\mathbb C}$. For a basis $s_1,\ldots,s_f$ of its
contraction image over the constants take the Wronskian
$\det(T^{i-1}s_j)_{1\le i,j\le f}$. It is nonzero. In a rational
frame divide by the first function, extracting its $f$-th power
by triangular row operations. Expansion along the resulting constant
column reduces dependence to that of the derivatives of the ratios.
Induction and the constant field computation above give the claim.
Rescaling $T$ by a unit $c$ changes the rows triangularly with
diagonal $c,c^2,\ldots,c^f$, giving twist $wf(f+1)/2$.

At each lift of $C$ at least $(p-j_C)_+$ independent vectors have
zero restriction as above. Their contractions remain independent
over constants, since a multiple of $\xi$ with zero residue there
vanishes. In a basis adapted to this lift the corresponding columns
vanish along it, including all derivatives by tangency. This also
shows that the left side is zero if $f=0$. Restricting to the inverse
image of a general line and dividing by $N$ proves (7.8), since
the $N$ lifts of each hit are distinct. Taking
$p=q_e$ proves the middle assertion of (7.7).

To bound the branch degree, first suppose $N>2$ and $r\ne0$.
Each inverse pair of primitive characters occurs in $E_{\mathbb C}$
by rationality, and at least one member has a nonzero contraction.
If $r=0$, (7.2) and the nonzero parallel period give a nonzero
primitive compact term. Rationality of compact cohomology and Hodge
decomposition supply a holomorphic form on at least one side of
every pair. Its contraction is nonzero since $\xi$ has a pole at
a cycle. This includes $N=2$. If $N=2$, $r\ne0$ and all residue
contractions vanish, $\xi$ itself is logarithmic. A fractional
coefficient $a_C>1$ would produce pole order $1+j(a_C-1)>1$
at ramification index $j$. Branching is then supported on $B$ and
(6.2) suffices. For $N=1$ there is no branch.

For each available nonzero contraction of character $\chi^k$,
inertia of order $j>1$ forces the vanishing order in a normal
parameter to be congruent to $kc$ modulo $j$ for a unit $c$ modulo
$j$ depending on the branch. A general line hit has $N/j$ preimages
and thus contributes at least $N\operatorname{dist}(kc/j,\mathbb Z)$
to the zero count $Nw$. Average over inverse pairs, or the sole
character for $N=2$. The distance ignores signs and units modulo
$N$ reduce uniformly to units modulo $j$ by prime-power decomposition.
The average of $\sin^2(\pi kc/j)$ is
$(1-\mu_{\rm M}(j)/\varphi(j))/2\ge1/4$ by Möbius inversion on
the sum of primitive roots, where $\mu_{\rm M}$ is the Möbius
function. Since $\sin^2(\pi x)\le4\operatorname{dist}(x,\mathbb Z)$,
the average distance is at least $1/16$. This proves (7.7).

### 7.6. A common pencil at large order

Let $\Delta$ be the union of $\Delta_{\rm br}$, the curves counted
in $a$ and the plane components of $\operatorname{supp} B$. Its
degree $b'$ is at most $b=2+28w+a$ by (6.2) and (7.7). We can
use any larger integer bound. Write $U_0=\mathbb P^2\setminus\Delta$
and $U'_0$ for its unbranched cyclic cover. The four forms in (7.2)
are regular on $U'_0$. Indeed they have no divisorial poles there
on the smooth unbranched model, and holomorphic coefficients extend
over omitted points. Their classes represent $[\xi]$ on the common
open set, even if $\xi$ has further poles. For compact forms alone
we may omit the residue curves.

**Presentation.** In generic coordinates take the equation of
$\Delta$ monic of degree $b'$ in $y$, the coefficient of $y^{b'-i}$
having $x$-degree at most $i$. The discriminant has degree at most
$b'(b'-1)$ by weighted homogeneity. Away from its zeros the affine
complement fibers in punctured lines by local motion of the roots.
Use the $b'$ meridians in boundary order of one regular fiber. Join
the base abscissa by straight paths to small triangular circuits
about the critical values, with distinct access rays and at most
eight segments per loop. Lift at a constant ordinate beyond all
roots over the paths and filling disks. The bundle over the punctured
line gives the free fiber group acted on by the free group of base
loops through their braids. Filling the deleted vertical lines kills
exactly the normal closure of the lifted base loops. Each line minus
the curve is connected, and puncturing a transverse null homotopy
records only conjugates of its meridian. Filling the line at infinity
likewise kills the boundary product. Thus $\Pi=\pi_1(U_0)$ has
the fiber generators, braid identifications and the product relation.
The empty curve gives the trivial group.

All relators have length at most $R_b$. Indeed on one segment of
real parameter $s$, let $y_i$ be the roots and $z_i$ the roots of
the coefficient-conjugated equation. Coincidence in a projection
$\operatorname{Re}(\eta y)$ forces a zero of
$$
 \prod_{i\ne j,\ k\ne h}
   \big(\eta(y_i-y_j)+\bar\eta(z_k-z_h)\big).
$$
By separate symmetry and the coefficient bounds this is a polynomial
of degree at most $b^4$. A generic common direction makes it nonzero
at every endpoint. A simultaneous event costs at most $b^2$ adjacent
swaps. In small disjoint disks around the distinct roots interpolate
linearly across the event, preserving the height order of each
coincident projection block, and separate the swaps by perturbation.
Each pair crosses at most once. Transport of the access arcs in
a half twist replaces adjacent meridians $a_1,a_2$ by
$a_1a_2a_1^{-1},a_1$ or the inverse change, of length at most three
per letter. Eight segments give the bound in (7.5).

**Deforming the character.** Assume $N>\mathcal T(b)$. Let
$\Lambda=\pi_1(U'_0)$, and let $\rho:\Pi\to\mu_N$ have kernel
$\Lambda$, with the convention that periods of a $\chi$-form
satisfy $f_0(gag^{-1})=\rho(g)f_0(a)$ for $a\in\Lambda$.
These periods extend to a twisted cocycle
$$
                 f(gg')=f(g)+\rho(g)f(g').
$$
For coset representatives $s_i$, average
$f_0(gs_i s_{\bar g i}^{-1})$ over the quotient indices $i$.
Factoring the product for $gg'$ gives the formula and restriction
recovers $f_0$. The same construction applies to any primitive
power of $\rho$.

Expanding the cocycle law on the relators gives necessary and sufficient
linear equations on generator values. Each matrix entry is a sum of
at most $R_b$ signed Laurent monomials in character coordinates, with
exponent vectors of $\ell^1$ norm at most $R_b$. If the rank at
$\rho$ is $k$, each minor of size $k+1$ has at most $M_b$ terms
of norm at most $bR_b$. Partition its terms at $\rho$ into minimal
vanishing sums.

In a minimal rational relation on at most $M_b$ roots of unity every
ratio has order dividing $M_b!$. Indeed divide by the first root and
take the least common multiple $m$ of the orders. For $p^j\Vert m$
group by the exponent of a primitive $p^j$-root modulo $p$. For
$j\ge2$ the first $p$ powers are independent over
$\mathbb Q(\zeta_{m/p})$ by cyclotomic degrees. Minimality forces one
group, contrary to the exact power. For $j=1$ the only relation
up to scale is the sum of all $p$ powers. The grouped coefficients
cannot all vanish by the same minimality argument, so $p\le M_b$.

Take rows given by exponent differences within each block and by
abelianized relators. Their norms are at most $2bR_b$ and their
values on $\rho$ have order dividing $M_b!$. Full column rank
would give a nonzero determinant of modulus at most $(2bR_b)^b$.
The adjugate would force $N\le M_b!(2bR_b)^b$. Thus a nonzero
integral vector orthogonal to the rows defines a homomorphism
$h:\Pi\to\mathbb Z$. Along $\rho\exp(sh)$ every block stays zero
and a fixed nonzero pivot stays invertible locally. Solving with
that pivot extends every cocycle differentiably, also in rank zero.
The same $h$ works at every primitive power $\rho^j$ by Galois
conjugacy of the blocks and ranks, using $\rho^j\exp(sh)$. On $\Lambda$ differentiation gives
$$
    \dot f(aa')-\dot f(a)-\dot f(a')=h(a)f_0(a').
$$
Consequently $h|_\Lambda\smile f_0=0$ in group cohomology and
on $U'_0$, by pullback under the classifying map.

If $F$ ranges over homogeneous component equations of $\Delta$ and
$h_F$ denotes the meridian value, the product relation gives
$\sum_F h_F\deg F=0$. Hence $h$ is represented by
$\theta=(2\pi i)^{-1}\sum_F h_F d\log F$. Its pullback is nonzero
by finite index. On a common smooth compactification the relevant
forms and $\theta$ are logarithmic. One may remove the finitely many
extra centers in the open set first and pull back the cup identity.
The degree-two injection of logarithmic forms into open cohomology,
by the same first-page degeneration as (7.1), gives
$\pi^*\theta\wedge z=0$ for every form $z$ in (7.2). Each nonzero
such form has nonconstant ratio to the invariant pullback by its
primitive character. The ratio is a first integral of the common
kernel by closedness.

**Counting on the common curve.** Take connected fibers as in
Section 7.2. All four forms descend to the same equivariant
$p:X\to Y$ since they have the same kernel when nonzero. Use the
descendant of $\ell$ if nonzero and a nonzero compact form otherwise.
Let $S_Y$ be its pole set. The two logarithmic forms have identical
pole sets on $X$ by (7.2), hence also on $Y$ by the fiber order
formula. The compact terms have no poles. Thus (7.2) expresses
the periods of $\xi$ through a single character on $Y\setminus S_Y$,
nonzero on every puncture meridian. Its value on each lifted parallel
is nonzero by Section 5.2. In particular (5.1) holds with the
identity projection, and $2g(Y)-2+|S_Y|>0$ by $N>6$.

The samples of Section 7.2 count all cycles at once.
In the notation of (7.4), let $h=2g(Y)-2+|S_Y|$, let $n$ be
the plane degree of the quotient pencil and let $b_0$ count real
branch values of even index. By the nonzero periods each lifted
parallel covers an entire fixed circle, and so does the central oval
by continuity. Hence each oval has at least two distinct hits on
the sampled fibers when $b_0\ge2$. Applying (7.4) to the chosen
differential and using Section 5.3 yields
$$
  \sum_O m_O\le \max(1,b_0/2)\,l\,n
       \le (6h/N)l\,n\le 6wl .
$$
Moreover a lifted carrier with a nonzero residue would be
polar for $\ell$, hence vertical over $S_Y$, contrary to this circle
image. At pole order one the residue cannot vanish, since the
transverse coefficient has a simple pole in a flow box. By (4.2)
every cycle therefore has $m_O\ge2$.

Finally $\varphi(N)^2/N\ge1/2$ by multiplying
$p^{j-2}(p-1)^2$ over $p^j\Vert N$. Thus for $N>2(q_e-1)^2$
either $r=0$ or $t\ge q_e$. Both give $a\le a_e$. When $w\ge1$
we have $b_e\ge q_e$, so $N>N_*(e)$ ensures that $b=b_e$ works.
When $w=0$ the branch curve is empty by (7.7), forcing $N=1$
by simple connectivity of $\mathbb P^2$. This proves
Theorem 7.2. $\square$

### 7.7. A finite bound below the pencil threshold

We give the second count for all minimal orders. Keep $a,t,q_e,a_e$
as above. The advantage of $a$ is that a pole of zero residue,
of any order, contributes nothing to it.

**Theorem 7.3.** With the explicit increasing majorants below,
$$
 \begin{aligned}
  \sum_O m_O&\le \mathcal H(e,a),\\
  \sum_O m_O&\le \mathcal H(e,a_e)
    &&\text{if } r=0,\quad t\ge q_e,\quad\text{or}\quad
                    \varphi(N)\ge q_e .
 \end{aligned}                                                    \tag{7.9}
$$
In particular for $q_d=2(d^2+d+1)+2$ the condition
$N>2(q_d-1)^2$ suffices for the degree-only bound
$\mathcal H(d,a_d)$. For $0<t<q_e$, one may replace $a$ by
$wt(t+1)/2+\sum_{j_C=t}\delta_C$ by (7.8). Thus only components
of full local rank require a further degree bound in this estimate.

For $b=2+28w+a$, abbreviate $N_b=\mathcal T(b)$ and put
$$
 \begin{aligned}
 D_b&=2^{100(b+2)^4}, & J_b&=3^{(100(b+2)D_b)^{12}},\\
 n&=bN_b, & C_b&=n!(2^{N_b}+10nJ_b)^n,\\
 G_b&=2n\max(b,N_b)C_b^2, & T_b&=nN_b G_b .
 \end{aligned}
$$
Set
$$
 \begin{aligned}
 \mathcal K(e,b)&=6wl+4lG_b+(e+3)lT_b^2(1+T_b^2),\\
 \mathcal H(e,a)&=\mathcal K(e,b)+l\,nN_b bC_b/2 .
 \end{aligned}                                                    \tag{7.10}
$$
These quantities are used as finite bounds. The quadratic estimate
(7.6) applies above its own threshold.

**Proof.** For $N>N_b$ the common pencil argument applies directly
with $b$ and gives $6wl$. Suppose $N\le N_b$. We construct integral
classes on $U'_0$ with bounded values on the lifted presentation
edges. We need control of their restrictions near $B$, since its
coefficients may have either sign.

**Loops near the boundary.** Resolve just $\Delta$ on the plane,
with reduced total transform $\mathcal D$ on $S_0$. At most
$100(b+2)^4$ blowups suffice. First separate and smooth the strict
curves. The sum of their arithmetic genera and pairwise intersections
starts at most $b^2$ and drops by $\binom m2$ at total strict
multiplicity $m\ge2$ by adjunction. The final contacts with the
reduced exceptional divisor total at most $b^3$, as each step adds
at most $b$. A single tangency of order $k\ge2$ becomes two contacts
of orders $k-1,1$. At a double contact blowing up lowers total order
by one, subtracting one on each old branch and adding a transverse
contact. Thus at most twice the total contact order further blowups
give simple normal crossings.

For each component of $\mathcal D$ consider the punctured normal
disk bundle over the component with crossings removed. Its meridian
and generators of its fundamental group have images in $\Pi$ given
by words of length at most $J_b$, with common access to that bundle.
We give details to keep this estimate uniform over the coefficients.

* On a strict component delete infinity and the discriminant fibers.
  This gives a covering of the punctured abscissa line, and the extra
  deletions induce a surjection on the required fundamental group.
  In the graph above the bouquet of base loops close each edge by
  paths in a spanning tree. This gives generators using at most
  $2b+1$ base loops. Offset the moving root by a small fixed nonzero
  constant in $y$. The resulting paths close, and together with a
  polygonal fiber meridian generate the tube image by the bundle
  sequence.
* On an exceptional use its creation chart, omitting infinity, later
  centers on it and final crossings. Take straight access paths to
  triangular loops about the omitted finite points, shift the normal
  coordinate by a small constant and include a normal meridian.
  Blowdown in these charts uses translations, linear changes and
  multiplication, so the projected segments have degree at most
  $D_b$. The generic line at infinity misses the original centers.
  Common access from the fiber base point to a tube base point takes
  two segments in a complex line avoiding its finite bad set.

There are at most $100(b+2)$ pieces per based loop. Polynomial pieces
may be perturbed to miss discriminant fibers, first moving junctions
and then adding small complex multiples of $s(1-s)$ to each abscissa.
Each forbidden value excludes only a real curve of choices. These
perturbations preserve homotopy by compactness and keep degree at most
$2D_b$. For a polynomial piece add the moving point to the root list.
For a shifted root add all roots shifted by the same constant, chosen
small enough that the two lists stay disjoint. The new monic equations
have at most $2b+2$ roots and coefficient degrees at most $2D_b$
times the index. The projection calculation of Section 7.6 thus
bounds the total number of swaps by
$$
                   m\le100(b+2)\,2D_b(2b+2)^6.
$$
Choose projection directions in an interval preserving the initial
meridian basis.

To read the word, run access paths from a far section on one side
of the projected list, then along the height direction to each
puncture and the moving point. Between swaps they vary by isotopy.
A root swap changes the basis by a half twist. When the marked point
passes a root the old and new access paths differ by at most one
meridian, since the closing arc in that strip encloses at most the
one puncture. Inserting the access path and its reverse between swaps
therefore costs at most $(m+1)3^{m+1}\le J_b$ letters. The far section
extends over a disk filling the base path by choosing it beyond all
roots there. Its loop is null, and one can start and end by the same
exterior segment from the original base point.

**Integral equations.** Use the connected $N$-sheeted cover of the
presentation complex in Section 7.6. It computes first cohomology
with deck action since this depends only on the fundamental group.
There are $b'N\le n$ generator edges. Impose the lifted relators
and $\Phi_N(\sigma^*)c=0$ on a cochain $c$. This selects the
primitive part, the whole space if $N=1$. A primitive cohomology
class admits such a representative by the rational deck projector.
We may impose zero periods on any lifted meridians or whole tubes.
For a meridian take the first closed power, of exponent at most $N$.
In each sheet orbit of a tube, close each generator edge by two tree
paths as before, using at most $2N+1$ generators. Changes of access
conjugate the tests simultaneously and do not affect vanishing on
all sheets.

The integer matrix has entries bounded by $2^{N_b}+10nJ_b$, using
the expansion of the cyclotomic polynomial in roots of modulus one.
Take independent pivot rows. Setting one free variable at a time
to the pivot determinant and the others to zero gives integral
spanning vectors by Cramer's rule, with each entry bounded by $C_b$.
An empty pivot uses the coordinate basis. We need at most $n$ such
classes.

**Two choices of restrictions.** Use a common resolution over
$S,S_0$, leaving the split real collars unchanged. Additional isolated
points deleted from $U'_0$ do not affect first cohomology. Test whole
tubes for all components of $\mathcal D$ whose strict transforms
on the common base map into $\operatorname{supp} B$ on $S$, including
maps to a point. Two local observations justify this choice.

At a crossing the normalized cover is a quotient of a bidisk by
a finite diagonal group, by taking roots of both coordinates. Zero
meridians on the two axes kill every residue over the crossing
since the local covering lattice of the punctured torus is spanned
rationally by the two lifted axis loops. Compact holomorphic forms
also restrict to zero on curves contracted to points of the finite
cover. Indeed resolving the rational lift from the bidisk dominates
the resolved neighborhood by properness, and only rational exceptional
curves occur over its origin.

First impose zero meridians everywhere in addition to the tube tests.
The resulting rational classes span
$$
 K=\ker\left(H^1(X,\mathbb Q)_{\rm prim}\longrightarrow
           \bigoplus_{J\ {\rm over}\ B} H^1(\widetilde J,\mathbb Q)
                                                     \right),       \tag{7.11}
$$
where the summands run over normalizations of curves mapping into
$\operatorname{supp}B$. Vanishing on meridians is exactly
compactness by the residue sequence. A curve over $B$ either contracts
on the finite cover of $S_0$ or dominates a lift of a tested component.
In the latter case the punctured tube surjects on the fundamental
group of the lifted curve after filling. Indeed over the smooth open
curve it is a circle bundle up to retraction, and finitely many
further points can be avoided. The point case was handled above.
This proves (7.11). The space is a rational Hodge substructure
by functoriality. The compact forms $u,v$ of (7.2) belong to
$K^{1,0}$ by Section 7.2.

Next retain the tube tests but impose zero meridians only where the
actual residues of $\xi$ vanish on the lifts of the component.
The class represented by (7.2) on $U'_0$ satisfies these tests
and is primitive because $\xi$ has primitive character.
For a tube, push loops avoiding further centers to small parallels
and use regularity and zero restrictions over $B$ from Section 7.2.
The meridians also agree on a common open set, even when
$\xi$ has additional poles with zero residues. Let $c_i$ be integral
spanning classes for this second system.
On the common resolution, with meridian vectors $z_i$, we have
$$
                       c_i=[\gamma_{z_i}]+k_i,
                    \qquad k_i\in K_{\mathbb R}.                  \tag{7.12}
$$
The difference is real and compact. On a lifted tested curve the
meridian vanishes, so the differential restricts off the crossings.
Its periods there are negatives of compact periods by the tube
tests, hence its puncture integrals vanish. The restriction is
holomorphic with real periods and is therefore zero. Thus the compact
part also restricts to zero. Equivariance of normalization preserves
the primitive subspace.

Call a connected component of $\operatorname{supp} B$ attached if
it contains a nonexceptional curve. Each $\gamma_{z_i}$ is regular
near the full inverse image of every attached component. Indeed the
image on $S_0$ of its total inverse image on the common base is a
connected union of curves in $\mathcal D$. It contains a curve, so
point images are already in that union. Its curves have zero actual
meridians and cannot meet an axis with nonzero actual meridian. At
such a crossing the strict zero axis still meets the total transform
of the other axis on the common base. Every new meridian over the
crossing has strictly positive winding in that second coordinate,
so its value is a nonzero multiple of that axis value on its local
covering torus. This contradicts regularity over $B$. Hence the
imposed zero meridians and the two-axis observation give the asserted
regularity, without any bound on the lengths of the exceptional trees.

### 7.8. The compact contribution

Count an orbit here if some member of $K$ has nonzero period on a
lifted oval, equivalently on a lifted parallel. This is independent
of the lift by deck stability. We prove the bound $\mathcal K(e,b)$
for their total return order. For this count alone one can use
$b=2+28w$, omitting the residue curves. Indeed above $N_b$ the
deformation in Section 7.6 applies simultaneously to every primitive
character on $K^{1,0}$ with that smaller complement. The common kernel
is real and deck stable because $K$ is, and (7.4) and the same
samples count all these periods. Otherwise the first system of
Section 7.7 applies with that complement.

For real one-classes put $P(x,y)=\pi_*(x\smile y)$ on $S$,
integral for integral arguments. For the integral spanning classes
$x_i$ of $K$ from (7.11) and their deck translates we have
$$
                     |P(x_i,x_j)\cdot H|\le G_b .                 \tag{7.13}
$$
To see this, compactify the general vertical line used in the
presentation. Take meridian petals in boundary order with disjoint
interiors meeting at the base point. There are $b'$ inner disks and
the exterior polygon. After lifting and filling, the faces are disks
of perimeter at most $\max(b,N)$ edges and total perimeter $2b'N$.
Choose smooth representatives with the specified edge integrals.
The discrepancies are a coboundary on the graph since cycle periods
agree, so extend vertex values and correct by exact forms. On each
face integrate the wedge by Stokes using a primitive of the first
form zero at its initial vertex. On a fixed oriented edge the
variation of the primitive from the tail cancels between the two
incident sides. The leftover constant is a partial sum of at most
$\max(b,N)$ edge integrals times an edge integral of the second form.
The bound $C_b$ on each integral proves (7.13).

If $K\ne0$, the generic rank of the holomorphic forms in $K^{1,0}$
is one or two. In rank one integrate the forms modulo the image of
integral one-cycles in their dual. This image is a full lattice since
$K$ is rational and that dual identifies over the reals with the
dual of $K_{\mathbb R}$ by Hodge decomposition. The map to the
resulting torus has curve image by the rank. Normalization and Stein
factorization give a connected-fiber map $p:X\to Y$ carrying all
the forms. Deck and real actions descend by equivariance of integration
up to translations. A primitive eigenform makes the deck action
faithful, and $Y/G$ is rational. Every curve over $B$ is contracted.
For genus at least two the proof of (7.4) with $h=2g(Y)-2$ and
the samples of Section 5.3 give $6wl$ for the whole space. This
argument uses only $h>0$, including when $N\le6$.

For genus one there are at most four branch values by Riemann–Hurwitz.
Let $\delta$ be the degree to $Y$ of the inverse image of a general
line. Every $x_i$ comes from an integral class on $Y$, since loops
off the critical values lift and can be closed inside connected
fibers. Some pair has nonzero intersection there because the complex
span contains a nonzero elliptic differential and its conjugate.
The line pairing is then $\delta$ times a nonzero integer.
Thus $\delta\le G_b$, and at most four samples on the quotient
together with the first inequality of (7.4) give $4lG_b$.

In rank two no primitive character and its inverse can both occur
on $K^{1,0}$. For $N=1,2$ all wedges would be invariant and hence
zero. Otherwise apply the common-pencil argument of Section 7.3
within $K$. An opposite pair puts a whole primitive eigenspace of
$K_{\mathbb C}$ in the pullback of curve cohomology. The quotient
of $K$ by its intersection with that pullback is rational and deck
stable, so it vanishes by cyclotomic irreducibility, contradicting
rank two. Consequently each eigenspace of $K_{\mathbb C}$ is wholly
holomorphic or wholly antiholomorphic. Let $J$ act by $-i$ and $i$
respectively. Discrete Fourier inversion on the deck group expresses
$J$ as a real combination of deck powers with coefficients of
absolute value at most one, prescribing zero at unused characters.

Use harmonic representatives and put
$$
      F=\sum_i x_i\wedge Jx_i,\qquad P=\pi_*[F],\qquad t_0=P\cdot H.
$$
Each summand is $2i x_i^{1,0}\wedge\overline{x_i^{1,0}}$, so $F$
is semipositive and positive definite on an open set by rank two.
Hodge index applied to $[F]-\pi^*P/N$, orthogonal to $\pi^*H$,
gives $P^2\ge N[F]^2>0$. Formula (7.13) gives $t_0\le nNG_b\le T_b$.

The classes $P$ and $P\pm P(x_i,x_j)$ are nef. On each normalized
component of an effective pullback, the absolute determinant of two
real harmonic forms is bounded in conformal coordinates by half the
sum of their squared norms. This proves the claim by integration.
The class $P$ belongs to the real span of the integral $P(x_i,x_j)$
since $J$ preserves $K_{\mathbb R}$. Some two of these integral
classes have nonzero intersection. Averaging nef intersections with
equal or opposite signs gives $P^2$ at least its absolute value.
Likewise for every effective integral curve $Z$, $P\cdot Z$
dominates all $|P(x_i,x_j)\cdot Z|$. Thus
$$
  P^2\ge1,\qquad P\cdot Z\in\{0\}\cup[1,\infty),\qquad
  P\cdot(D+A)=P\cdot\mathcal N\le lt_0.                        \tag{7.14}
$$
The equality follows from (7.11). A detected carrier $C$ satisfies
$P\cdot C>0$ by nonzero restriction of a holomorphic part to a lift.

Write $P=t_0H-\sum_i y_i E_i^*$. Then $\|y\|^2\le t_0^2-1$,
and each $y_i=P\cdot E_i^*$ is zero or at least one. Restrict the
curve multiplicity vector $m$ of $C$ to the at most $t_0^2$ positive
indices. For $\delta_C=H\cdot C$ the genus drop gives
$\sum_i m_i(m_i-1)\le(\delta_C-1)(\delta_C-2)\le\delta_C^2$.
Cauchy–Schwarz gives $\|m\|\le\delta_C+t_0$. Consequently
$$
 P\cdot C\ge t_0\delta_C-\sqrt{t_0^2-1}(\delta_C+t_0)
          \ge \delta_C/(2t_0)-t_0^2 .
$$
For positive intersection this gives
$\delta_C\le2t_0(1+t_0^2)P\cdot C$. By (6.3) and Harnack the
number of ovals on $C$ is at most
$g_C+1\le2+w\delta_C/2\le(e+3)\delta_C/2$.
Multiply by its coefficient in $D+A$, equal to $m_O$ on each oval
by (4.2), and sum using (7.14). This gives the last term of
$\mathcal K(e,b)$.

### 7.9. Counting the remaining periods by flux

For any nef class $P$ on $S$ orthogonal to the attached components
of $\operatorname{supp} B$ we have
$$
                      P\cdot(D+A)\le lP\cdot H.                   \tag{7.15}
$$
Indeed for all remaining components $E_i$ of that support, let
$Q=-(E_i\cdot E_j)$. Add to $P$ their combination with coefficients
$Q^{-1}(P\cdot E_i)_i$, nonnegative as in Section 6.2. The sum
is nef since the tested intersections become zero and the others
can only increase. It is orthogonal to $B$. The added components
are exceptional and disjoint from $D+A$. Applying (6.1) to the
new class proves (7.15).

For a real meridian vector $z$ in the kernel of the divisor class
map, $Z(z)=\sum_J |z_J|J$ is nef on $X$. The positive and negative
parts of $\sum_J z_J J$ are numerically equivalent with disjoint
sets of components, so at least one and hence both have nonnegative
intersection with any curve. Their sum has nef pushforward by the
projection formula. For a twist $\iota=g\tau$ and a class of (7.12)
put
$$
          z^{i,\iota}_J=((z_i)_J-(z_i)_{\iota J})/2,
          \qquad Z_{i,\iota}=Z(z^{i,\iota}).
$$
The class relation persists. The real-period differential
$\gamma=\gamma_{z^{i,\iota}}$ satisfies $\iota^*\bar\gamma=\gamma$
by uniqueness and reversal of meridians. It is regular near all
attached components by Section 7.7 and symmetry. Therefore
$$
 Z_{i,\iota}\cdot\pi^*(D+A)
     \le l Z_{i,\iota}\cdot\pi^*H\le lNb C_b .                    \tag{7.16}
$$
Indeed over a line hit of inertia $j$ the lifted meridian uses $j$
traversals of a generator up to conjugacy, of value at most $jC_b$.
There are $N/j$ points and the same estimate holds for the permuted
coordinates. Exceptional components contribute zero against $H$.

Consider each of the $N$ lifts of a cycle missed by $K$. Its nearby
parallel avoids $\Delta$, since all its components are invariant and
there is only one invariant germ at a regular point. The parallel has
nonzero $\xi$ period, so some integral class $c_i$ has period of
absolute value at least one there. The compact part of $c_i$ has zero period there
by (7.12) and the choice of cycle. Choosing the twist fixing the sheet and taking the
odd meridian vector preserves this period, since on the fixed loop
$\iota^*\bar\gamma_{z_i}$ has the same real integral as $\gamma_{z_i}$.

On a normalized lifted carrier $Y$ containing a fixed oval, the
coordinate of the odd vector at $Y$ vanishes. Thus $\gamma$ restricts
logarithmically. Its real periods follow by pushing loops off $Y$.
The sum of absolute puncture integrals is at most $Z_{i,\iota}\cdot Y$
by restricting the local logarithmic equations. There is no other
boundary germ near the fixed oval, so its period equals the limiting
parallel period. On the punctured curve $u=\operatorname{Im}\int\gamma$
is single valued. With base point on a fixed oval, $u\circ\iota=-u$,
placing the fixed locus on the zero level. A puncture integral $v$
gives $-v\log|s|/(2\pi)$ plus a harmonic remainder in a parameter $s$.
By Green's formula on $u>0$ with puncture disks removed, the flux
through the zero level is $\sum_{v>0}v=\sum|v|/2$. Indeed the
outward normal derivative there is $-|\nabla u|$, and the circles
at positive ends contribute $v$ in the limit. Critical zeros have
finitely many local arcs by the holomorphic primitive and cost
vanishing flux on excision. The constant case is immediate.
Cauchy–Riemann gives $|\gamma|=|\nabla u|$ along regular zero arcs,
in arclength density. Hence
$$
      \sum_{\widetilde O\subset Y\ {\rm fixed}}
           \left|\int_{\widetilde O}\gamma\right|
                    \le Z_{i,\iota}\cdot Y/2 .
$$
Each such carrier occurs with coefficient $m_O$ in $\pi^*(D+A)$
by generic nonramification. Sum over carriers, classes and twists.
There are $N$ detected lifts per remaining cycle, even if several
lifts belong to one connected curve. By (7.16),
$$
 \sum_{O\ {\rm missed\ by}\ K}m_O
    \le \frac{l}{2N}\sum_{i,\iota} Z_{i,\iota}\cdot\pi^*H
    \le l\,nNb C_b/2 .                                              \tag{7.17}
$$
This and the compact count prove (7.9) by (7.7)–(7.8). $\square$

**Corollary 7.4.** At $N=1$ take one polynomial $F_j$ from each
nonreal conjugate pair in (4.3) with nonzero imaginary residue.
Let $s$ be the number of pairs, $a_{\rm ang}=2\sum_j\deg F_j$,
$b_1=2+12w+a_{\rm ang}$ and $C_1=s!(2b_1D_{b_1})^s$. Then
$$
              \sum_O m_O\le l s\,a_{\rm ang} C_1/4.              \tag{7.18}
$$
The degrees of the real poles do not enter this estimate.

**Proof.** By (4.3) real parallel periods are those of
$i\sum_j\operatorname{Im}(c_j)d\log(F_j/\bar F_j)$. Resolve the
union of these plane curves and the plane support of $B$ as in
Section 7.7. At each component with zero imaginary residue impose
$\sum_j x_j\operatorname{ord}(F_j/\bar F_j)=0$.
The vector of imaginary residues solves this system. The matrix entries
are bounded by $2b_1D_{b_1}$ in absolute value, since each new order
adds the strict multiplicity, at most the degree, to the orders at
at most two parents. The determinant argument of Section 7.7
gives at most $s$ integral spanning vectors of size at most $C_1$.

For each such vector $x$, the function $F_x=\prod_j(F_j/\bar F_j)^{x_j}$ is a unit
near the attached components. Indeed the imaginary residue vanishes
over $B$ and the crossing argument following (7.12) applies to its
imaginary coordinates alone. The positive and negative divisors of
$F_x$ on $S$ are linearly equivalent, without common components,
so their class is nef and orthogonal to the attached components.
Its plane degree is at most $\sum_j|x_j|\deg F_j$. Each cycle has
nonzero winding for some $F_x$ by the spanning property. The winding
is even as in (6.12). Thus a general unit-circle value has at least
two preimages on the oval. The corresponding fiber has the class
of the pole divisor, and each hit costs $m_O$ against $D+A$.
Summing (7.15) gives (7.18). $\square$

More generally the same argument gives
$\sum_O m_O\le(l/2)\sum_x\deg F_x$ for any such integral family
whose real span contains the imaginary-residue vector and whose
functions are units near the attached components.

For arbitrary $N$, when the residues of $\xi$ lie on a single real line
in $\mathbb C$, the compact count of Section 7.8 covers every
simple cycle. Indeed write $r=\alpha z$ with $z$ real. For a
lifted carrier of nonzero residue $r_Y$ the ratio of a parallel
$\ell$ period to $r_Y$ is purely imaginary by
$\ell=2\pi i\alpha\gamma_z$. It is also real, since on that sheet
a common phase makes both the differential and its residue real for
the fixing twist, by (7.2). The period is therefore zero, so the
compact part detects that cycle. A simple pole has nonzero residue.
Only higher cycles remain, to which (6.15) applies.

## 8. Prescribed covering order and prescribed return order

The period estimate controls a full extremal problem even when both
orders are specified. For integers $N\ge1$ and $m\ge1$, let $H_{N,m}(d)$
be the maximum number of limit cycles of return order exactly $m$
among fields of degree at most $d$ with the following properties.

* The least order of a logarithmic solution of (2.1) is $N$.
* On its cyclic cover there is a single choice of data in (5.1)
  with $2g-2+|S|>0$ detecting every limit cycle.

Use zero for the empty maximum. The field need not have a prescribed
ruling, degree of the integrating data or genus of the auxiliary curve.

**Theorem 8.1.** For every $d\ge1$ put $s_{N,1}=2N+8$ and
$s_{N,m}=2m+6$ for $m\ge2$. Then
$$
 \left\lfloor\frac{d+1}{s_{N,m}}\right\rfloor^2
       \le H_{N,m}(d)\le\frac{6(d+2)(d-1)}{m}.
                                                              \tag{8.1}
$$
For every fixed $N,m$ the limit exists and satisfies
$$
 \lim_{d\to\infty}\frac{H_{N,m}(d)}{d^2}
     =\sup_{j\ge1}\frac{H_{N,m}(j)}{(j+1)^2}
     \in\left[\frac1{s_{N,m}^2},\frac6m\right].
                                                              \tag{8.2}
$$

**Proof.** Theorem 5.1 gives the upper bound. The uniqueness
argument in Section 7.4 identifies the least covering order from
the denominators whenever a cycle exists.

### 8.1. Return orders at least two

Assume $m\ge2$. Write $z=x^2+y^2-1$, $t=y/x$ and set
$$
    H(t)=\frac{t^2+2}{t^2+1},\qquad
    \beta=\frac{dt}{t^2+1}+\frac{2\,dt}{t^2+3},\qquad
    J=\prod_{j=1}^3(y^2+jx^2).
$$
Define the polynomial field by its differential
$$
    \omega=J\left((1-m)\,dz-\frac{z}{N}\,d\log H
                                   +z^m\beta\right).         \tag{8.3}
$$
Indeed $dt/(t^2+j)=(x\,dy-y\,dx)/(y^2+jx^2)$ and $H$ is the ratio
of two quadratic forms. The degree is at most $2m+5$ and the field is
regular on $z=0$. On the cover $w_0^N=H(t)$,
$$
         \frac{\omega}{Jz^m w_0}
               =d\left(\frac{z^{1-m}}{w_0}\right)
                    +\frac{\beta}{w_0}.                    \tag{8.4}
$$
Thus (2.1) holds with $R=(Jz^m)^N H$. The four simple zeros and
poles of $H$ on the direction line give an irreducible covering
equation, also after adjoining the independent variable $x$.

The circle $z=0$ is periodic. Choose the positive root on the real
direction circle. On a nearby trajectory the change in
$z^{1-m}/w_0$ over one turn equals minus the integral of $\beta/w_0$.
This integral is nonzero since $H$ is positive and $\beta$ has strict
sign in the angular coordinate. The direction circle is traversed
twice, with a constant orientation, because the angular velocity has
no zero in a sufficiently thin collar by (8.3). Returning to the same
section therefore gives
$$
                 h(z)^{1-m}=z^{1-m}+c,\qquad c\ne0 .
$$
Taking the local branch preserving the side gives
$h(z)=z+c z^m/(1-m)+O(z^{2m-1})$. This proves isolation and exact
order $m$. The residue along either line over $t^2+2=0$ is an integer
plus $1/N$, so the least order is $N$ by uniqueness.

Take the smooth projective direction curve $w_0^N=H(t)$ as the
period curve. The second term in (8.4) comes from it and has simple
poles with nonzero residues over $t=\pm i\sqrt3$, with $N$ distinct
points over each. The map is equivariant since $w=Jz^m w_0$.
Riemann–Hurwitz gives $2g-2=-2N+4(N-1)=2N-4$.
For $N\ge2$ the indicated punctures already give strict positivity.
For $N=1$ the differential is
$(3t^2+5)\,dt/((t^2+2)(t^2+3))$, so the other two poles
$t=\pm i\sqrt2$ also have nonzero residues.
Thus all hypotheses of the extremal problem hold.

### 8.2. The hyperbolic case

Keep $z,t,H,\beta,J$ from Section 8.1. Put $U_j=y^2+jx^2$,
$G_0=U_1z^N-U_2$ and $Y=z/w_0$ on $w_0^N=H$. For a positive
constant $c$ to be chosen, set
$$
 \omega=J\left[U_2\left(dz-\frac{z}{N}d\log H\right)
                        +cG_0\beta\right].
$$
Its degree is at most $2N+7$. Direct division gives
$$
          \frac{\omega}{JG_0 w_0}
           =\frac{dY}{Y^N-1}+c\,\frac{\beta}{w_0}.         \tag{8.5}
$$
Both terms are closed, and $R=(JG_0)^N H$. The divisor over
$t^2+2=0$ again ensures denominator $N$.

On the positive real sheet the graph $Y=1$ is the smooth oval
$x^2+y^2=1+H(t)^{1/N}$. The polynomial form there is a nonzero
multiple of $dY$, with nonzero radial derivative of $Y$. Along nearby
solutions the scalar equation is
$dY=-c(Y^N-1)\beta/w_0$. Its linearization gives a multiplier
$\exp(-cN\oint\beta/w_0)\ne1$ in the orientation of a turn.
Thus the oval is isolated and hyperbolic.

Let $E_1$ be the rational span of the periods of $dY/(Y^N-1)$
on the punctured sphere, and $E_2$ the rational span of the periods
of $\beta/w_0$ on the punctured direction curve. These spaces are
countable by finite generation of the two homology groups. Choose
$c>0$ outside the countable set of positive ratios $v_1/v_2$ with
$v_i\in E_i$ and $v_2\ne0$. Then $E_1\cap cE_2=0$. A rational-linear
projection annihilating $E_1$ and fixing $cE_2$ extends to $\mathbb C$
by a vector-space basis. This gives (5.1) with the same puncture
condition as in Section 8.1.

Every limit cycle of this field is detected. Indeed the origin is a
zero of the field. Elsewhere the $U_j$ are strictly positive, and
(4.2) requires a cycle to lie on $G_0=0$. On the positive sheet a
real solution of $Y^N=1$ other than $1$ could only be $-1$. It would
give $x^2+y^2=1-H(t)^{1/N}\le0$, which is impossible off the origin.
Thus the oval already found is the only possible cycle, and its
period from the second term of (8.5) is nonzero. This proves the
required seed for $m=1$.

### 8.3. Replication with the same period condition

It remains to show replication within this class. Take a field of
degree at most $j$ with a nonempty finite selection of order-$m$
cycles. Apply the two degree-$a$ Chebyshev maps of Section 4.1.
Their scaling and translation can be chosen to cover a common
rectangle containing all selected cycles, while their finitely many
critical values avoid all vertical and horizontal affine components
of the divisor of $R$. This is possible since the critical values are
the endpoints of the enlarged coordinate intervals for $a>1$.
The product map $\rho$ is finite and surjective over $\mathbb C$,
with branch values on these lines only. Each irreducible affine
component of the divisor therefore has a preimage component mapping
onto it with ramification index one at its generic point. Divisor
orders on these components are unchanged. In particular the least
common denominator stays $N$, since the logarithmic solution pulls
back and an isolated cycle persists. The new cyclic cover maps
dominantly and equivariantly to the original one by
$(x,y,w)\mapsto(\rho(x,y),w)$. The closed form is its pullback,
so composition gives (5.1) with the same character and curve.

For any limit cycle $C'$ of the pullback, including a cycle meeting
the critical locus, Proposition 4.3 gives a target limit cycle and
a nonzero signed degree $r$. Thus the following argument covers
all cycles of the new field.

Locally along $C'$ the pullback of a transverse coordinate at its
image has nonzero differential, since it is proportional to the
nonvanishing pulled-back defining form. A sufficiently thin punctured
collar of $C'$ therefore maps into the punctured target collar.
The parallel loop maps with degree $r$ there. Choose the side mapping
to a detecting side and a sheet mapping to a detecting sheet, possible
by local transversality and the common root equation. The projected
period of the new closed form is then $r$ times a nonzero projected
period of the target. This verifies the condition for all new cycles.

Analytic conjugacy or inversion of return germs preserves the exact
order $m$ on all $a^2$ rectangles. Hence
$$
             H_{N,m}((j+1)a-1)\ge a^2 H_{N,m}(j).
$$
Applying this to the two constructions proves the lower bound in (8.1). For fixed
$j$ take $a=\lfloor(d+1)/(j+1)\rfloor$ and use monotonicity, as in
Theorem 4.1, to obtain (8.2). $\square$

For $m\ge2$ both bounding constants in (8.2) are independent of $N$.
For $m=1$ the lower estimate here depends on $N$. The same proof
for the total count, with no prescribed return order, gives a
limiting coefficient in $[1/100,6]$ for every $N$, using the
order-two construction. These limits are for the class in Theorem 8.1.

**Corollary 8.2.** Write $F_N(d)$ for the supremum of the number
of limit cycles among **all** fields of degree at most $d$ with least
covering order $N$, and $F_{N,m}(d)$ for the analogous count at
exact return order $m$. Use zero for an empty class. For every
$d\ge1$ and every $N>N_*(d)$,
$$
 \begin{aligned}
 \left\lfloor\frac{d+1}{10}\right\rfloor^2
      &\le F_N(d)\le 3(d-1)(d+2),\\
 F_{N,1}(d)&=0,\\
 \left\lfloor\frac{d+1}{2m+6}\right\rfloor^2
      &\le F_{N,m}(d)\le\frac{6(d-1)(d+2)}m
                          \qquad(m\ge2).
 \end{aligned}                                                \tag{8.6}
$$
In particular, along every sequence $N(d)>N_*(d)$, the maximal total
count and each maximal count at fixed $m\ge2$ have order $d^2$ with constants
independent of the sequence.

**Proof.** The threshold in (7.5) is increasing. For a field with
a cycle, $e\le d$ gives $N>N_*(e)$. The common curve in Section 7.6
satisfies (5.1) for every cycle with the identity on periods.
Consequently $F_{N,m}(d)=H_{N,m}(d)$ in this range. Formula (7.6)
excludes order one and bounds the total count. Use (8.1) at order
$m$ for the last line and at order two for the first. $\square$

## 9. Distinct zeros on first-return intervals

Take a compact transverse arc $J$ that is a graph over the $x$-axis
in $F(x,y)=0$, with $F_y\ne0$ along the graph and $\deg F\le k$.
Use $s=x$ on $J$. Let $R$ be the first return to $J$ on a
nondegenerate interval $I$. Assume that at each point of $I$,
including any included endpoint, the return agrees locally on $I$
with the analytic continuation of that flight to the extended
transversal. In particular the complete returns of Theorem 1.1 have
this property with $k=d$.

**Theorem 9.1.** Fix integers $d,k,b\ge1$ and $r\ge0$. There is
a finite $K(d,k,r,b)$ such that for every field of degree at most $d$,
every such return and every real polynomial $P$ of degree at most $b$,
the function
$$
       D_P(s)=P\big(s,(R^{(j)}(s))_{0\le j\le r}\big),
                  \qquad R^{(0)}=R,
$$
either vanishes identically on $I$ or has at most $K(d,k,r,b)$
distinct zeros there. In particular, if $L(V)$ counts limit cycles
by geometric image, then
$$
       L(V)\le B_{\rm geom}(d)
       :=(2d^2-d)\max\{1,K(d,d,0,1)\}.               \tag{9.1}
$$

**Proof.** We use the analytic passage estimates of
[OpenAI, *Uniform bounds for planar polynomial limit cycles*,
24 September 2026](https://github.com/openai/math/blob/main/preprints/uniform-bounds-for-planar-polynomial-limit-cycles-September-24-2026/uniform-bounds-for-planar-polynomial-limit-cycles-September-24-2026.pdf),
abbreviated below as OA. Its Theorem 1.1 gives uniform finiteness
for geometric images. To count zeros of $D_P$ we use a chain with two
endpoints on a section. OA, Theorem 11.4 concerns closed words of
periodic orbits. We give the construction and the counting argument
for open chains here.

### 9.1. Analytic equations for a finite chain

On the fixed square use OA, Sections 9.1 and 9.5 and Theorem 9.7.
The open pieces and their frontiers form globally subanalytic
families with the coefficients as parameters. The boundaries split
uniformly into points and regular analytic arcs, each transverse,
tangent with nonzero velocity, or stationary. Use also the finite
refinements of OA, Theorem 10.1. If the horizontal velocity vanishes
identically, no vertical trajectory returns to a graph over $x$.

For a compact positive-length run inside a prepared open piece,
use its two physical endpoints as variables. OA, Theorem 10.1
and Lemma 10.3 give auxiliary variables with regular, locally unique
defining equations and one scalar equation for passage. Locally
eliminate the auxiliaries. On the resulting graph the scalar row
is the mismatch of the two transverse coordinates transported
along the run, up to a nonvanishing analytic factor. This holds
for nearby proposed endpoints before imposing the row. A reversed
clock gives the same relation since the transverse transport is
locally invertible. For short connecting arcs use OA, equation
(11.3), in a physical coordinate $X$ with nonzero velocity.
Order the two arguments by increasing $X$, put
$\Delta=X_+-X_->0$, $r^2=\Delta$, $r>0$, and use
$X=X_-+\Delta t,\ Y=Y_-+rz$. The equation for $z$ is
$$
 \frac{dz}{dt}=
 \frac{r V_Y(X,Y)/V_X(X_-,Y_-)}
      {V_X(X,Y)/V_X(X_-,Y_-)} .
$$
As the connector shrinks at a fixed regular point, its numerator
and denominator approach $0$ and $1$ in coefficient space. The
solution from $z(0)=0$ on $[0,1]$ is analytic on a fixed small box
of coefficient data by analytic ODE dependence. Equating $z(1)$
to $(Y_+-Y_-)/r$ gives precisely one transverse row. The positive
root and all coefficient variables are determined by regular
equations. This includes connectors at either end of an open chain.

**A component bound for the chain.** Take a fixed finite ordered
list of these links with separate initial and final points, identifying
only neighboring endpoints. Keep the field and its preparation
parameters common to the entire list and to all starts using it. Every argument depending on proposed endpoints
is an unknown subject to its defining equations. Keep the domain
tests and all such equations in OA, Section 11.2. We may add polynomial
rows, further variables, fixed finite derivatives, arithmetic operations
and strict tests, with the nonzero domains of all divisors retained.
For each fixed resulting system, the number of connected components
on a full row rank chart of any parameter fiber is uniformly bounded.
Here and below row rank in a fiber is taken in the unknowns.

To justify this application, first consider isolated solutions when
**all** coordinates are free. Use OA, Theorem 5.7 with its hypotheses
verified as in OA, Section 11.3. We spell out why the two free ends
are allowed. The kernel list and the open argument domains are fixed
link by link. The list of positive margins as in OA, Definition 11.1
includes box faces, clock and state margins, and the squares of
divisors. A bounded limit keeping the margins positive is admissible
in every link. Coincidence of an outgoing and an incoming point,
when required, is just a pair of polynomial equations. No domain
test involves closing the chain.

For any fixed system obtained by the indicated operations, clear
denominators at their tested nonzero values. On a proposed sequence
of isolated solutions, apply OA, Theorem 10.1(3) to each of the
finitely many transfers and the finite list of derivatives used.
Successive subsequences give one choice of regimes and internal
subdivisions for the entire list. Keep the new graph equations.
OA, Lemmas 11.5–11.6 give a locally unique lift and express every
old derivative by the corresponding finite derivatives with tested
denominators. At a bounded enlarged limit, OA, Lemma 10.6 and
the denominator clearing give analytic equations near the limit,
even when some margins tend to zero. Open tests preserve the germs
at the selected points. Local finiteness of analytic components
excludes infinitely many isolated points there.

At an unbounded enlarged limit, take the common scale coordinates
of OA, Section 2 on **all** divergent entries. By the divergent
case of OA, Section 11.3, Theorems 6.1, 7.1, 8.1 and 10.1 supply
the expansions and the coefficient identities under retesting
required by Definition 5.6 for each independent transfer. The
added endpoint coordinates, polynomial rows and derivative factors
have exactly the closure in Lemma 11.6. A divergent coordinate
occurring only polynomially contributes powers of the scales, while
a bounded one is an ordinary analytic argument. Neither changes a
kernel identity. All ties remain equations during the independent
tests. Thus the same normalizations and finite operations of OA,
Theorem 4.4 apply also with independent ends. Recovery in OA,
Lemma 11.7 uses local uniqueness of the added graphs over the old
tuple, which includes both ends. The free variation therefore
changes that tuple. These are the two alternatives of OA, Theorem 5.7,
which applies to the open list with all of its own rows
and tests retained.

For clarity, here is the passage from this finiteness to a uniform
bound, in the form of the projection principle of OA, Theorem 11.2. First take
a square system $K(y,p,v)=0$ with one scalar parameter $v$ singled
out. Add $(\det K_y)^2>0$ to the margins $g_i>0$. At fixed $p$,
freeing $v$ gives curves with tangent
$$
 D=\partial_v-(K_y^{-1}K_v)\cdot\nabla_y,\qquad
 H=|y|^2+v^2+\sum_i g_i^{-2}.
$$
Each connected component is one integral curve, as maximal integral
curves are disjoint open subsets of this manifold. Since $Dv=1$,
each contains at most one point at a prescribed $v$. If fiber counts
were unbounded, choose a sequence of witnesses with increasing counts.
For one constant $c$, choose $-c$ a regular value of $DH$ on all
these countably many curves by Sard's theorem. On each component
$H+cv$ attains a minimum by the positive-margin compactness just
verified. There $DH+c=0$ and $D^2H\ne0$. This gives a regular
square system with one fewer parameter. Induction ends at finiteness
with all coordinates free.

For $F(p,x)=0$ with full row rank on a specified minor chart,
include its squared minor among the margins and put
$\rho=|x|^2+\sum_i g_i^{-2}$. Minimize $\rho+\ell\cdot x$ on
each component. For that fiber choose $\ell$ a regular value of
$(x,\lambda)\mapsto F_x^{\mathsf T}\lambda-\nabla\rho$ on
$\{F=0\}\times\mathbb R^m$, where $m$ is the number of rows. This manifold has
dimension $\dim x$. The multiplier equations at the minima,
adjoined to $F=0$, are square and regular. The square bound is
uniform also in $\ell$, so it bounds the component count. All
these constructions retain the original link equations and tests.

### 9.2. From a first flight to a chain

We bound the simple solutions of $D_P(s)=c$ uniformly in $c$.
Take any finite selection. A single translation and positive dilation
put $J$ and the selected flights inside the fixed square. Under
$s\mapsto as+b_0$ the return becomes $aR(s)+b_0$ in the new
coordinate and the derivatives of positive order $j$ scale by
$a^{1-j}$. Changing the coefficients of $P$ preserves simplicity
and its degree bound.

Split the subdivision arcs at isolated intersections with $J$ and at
the ends of overlaps with $J$. The number of resulting arcs and points
is bounded in terms of $d,k$ by globally subanalytic cell decomposition
with parameters, as in OA, Section 9.1.
Indeed $J$ ranges in a semialgebraic family of bounded complexity.
Decompose the simple-root locus $F=0$, $F_y\ne0$ over the abscissa
with coefficients and interval endpoints as parameters. Over each
open base interval the graph follows one of the finitely many ordered
root graphs, and continuity fixes the intervening points.

A first flight has no repeated point except possibly its two ends,
by uniqueness and the absence of an earlier return. For distinct
ends, closing the flight by the intervening subarc of $J$ gives a
Jordan curve. For equal ends the flight itself is a Jordan curve.
A transverse subdivision arc disjoint from $J$ meets this curve
at most once. The crossing orientation is constant along the arc,
whereas consecutive crossings would alternate between entering and
leaving. Between two proposed hits the intervening compact subarc has
only finitely many hits by transversality.

Set aside starts whose flight interiors meet a point piece or a
tangent arc. Each point off $J$ belongs to at most one such interior,
since backward uniqueness determines its preceding hit on $J$.
A tangent arc disjoint from $J$ meeting an interior lies entirely
in it. The intersection is relatively open by uniqueness and
relatively closed by compactness of the closed flight and avoidance
of its ends. Thus the number of starts set aside is uniformly bounded.
No part of $J$ meets a flight interior.

Every remaining first flight meets the boundary in a uniformly
bounded number of interior events. Trim its runs in open pieces to
positive-length compact subarcs. Connect consecutive trimmed ends
and the two original endpoints by the short links of Section 9.1.
They can be chosen disjoint except for joints, since a velocity
component is nonzero at every event. The same construction works
when the two original endpoints agree, keeping two copies. Thus
the list of chain types is finite, independently of flight duration.

### 9.3. Differentiation with the section endpoints free

For $h$ links let $X$ consist of the $2(h+1)$ coordinates of the
planar points and the $a$ auxiliary unknowns. Denote the final abscissa by $Y$. Append the two endpoint
rows $F=0$ and the initial abscissa row $x_0=s$ to the $h$ scalar
link rows and $a$ auxiliary equations. This gives
$$
                 E(\alpha,s,X)=0
$$
with $h+3+a$ rows, where $\alpha$ includes the common parameters.
The coefficients of the field and of $F,P$ and the level $c$ are
common to all selected starts in each chain type. Local positions
of the joints are variables in $X$.

At a physical solution the auxiliary rows have an invertible block.
After their elimination each link transports one transverse
coordinate in local flow coordinates. Its differential, up to a
nonzero factor, is $dr_i-c_i\,dr_{i-1}$ with $c_i\ne0$, independently
of tangential shifts. The initial point is fixed at fixed $s$ because
$F_y\ne0$. Propagate the transverse equations forward and use
transversality to $F=0$ to fix the final tangential coordinate.
The $h-1$ internal tangential positions are free. This proves full
row rank in $X$. On the local solution manifold the physical
transports compose to the analytic flight germ, so $Y=R(s)$
independently of the free positions.

Choose an invertible maximal block $E_U$ of the $X$ columns and
keep the other columns fixed when varying $s$. On this open chart
put
$$
 A=\partial_s-\sum_j(E_U^{-1}E_s)_j\partial_{U_j},
 \qquad f=P\big(s,(A^jY)_{0\le j\le r}\big).              \tag{9.2}
$$
The vector field $A$ fixes the parameters, kills all rows of $E$
and has $As=1$. Near the represented flight on the solution
manifold, $f=D_P(s)$. Append $f-c=0$ and the test $(Af)^2>0$.
Both operations are allowed by Section 9.1. The added row is independent of the
old rows in $(s,X)$ because its derivative along $A$ is nonzero.

Near a represented simple hit the new equation fixes $s$. Analytic
continuation makes $s$ constant on the entire connected component
of that regular fiber. Thus a component represents at most one start,
even though distant points of the component need not describe
physical flights. Apply the component bound of Section 9.1, sum over the charts,
and add the discarded starts. This bounds the number of selected
simple solutions by some $W(d,k,r,b)$. The selection was arbitrary.

If $D_P$ is not identically zero, take any finite selection of its
zeros. At each choose a short one-sided interval in $I$ on which
the derivative is nonzero away from the zero. Such intervals exist
by analyticity, also at endpoints belonging to $I$, and may be chosen
disjoint. For one sufficiently small $c>0$ each interval contains
a simple solution at level $c$ or $-c$. Hence $K=2W$ suffices.

In particular $D_P=R-s$ gives simple zeros precisely at hyperbolic
fixed points. Taking $c=0$ in the simple count bounds their number
on each interval by $W(d,k,0,1)$, counting both signs of stability.
With Theorem 1.1 this gives a degree-only bound on hyperbolic
periodic images. Proposition 1.5 transfers that bound to all limit
cycles in the unrestricted degree class.

For the direct estimate (9.1) use Theorem 1.1 on any finite selection. On
every nonsingleton group $R-s$ has isolated zeros at the selected
hits and so cannot vanish identically. Taking $D_P=R-s$ bounds each
such group by $K(d,d,0,1)$. Counting each singleton once proves
(9.1). Taking $D_P=R'-1$ also bounds the number of critical points
of the displacement by $K(d,d,1,1)$ on these intervals. Indeed an
identically zero derivative of the displacement would make it
constant, hence zero by its endpoint values. $\square$

**Corollary 9.2.** For the geometric image count $F_N(d)$ of
Corollary 8.2, every $d,N\ge1$ satisfies
$$
     \left\lfloor\frac{d+1}{10}\right\rfloor^2
        \le F_N(d)\le B_{\rm geom}(d)<\infty .             \tag{9.3}
$$

**Proof.** The order-two construction in Theorem 8.1 gives the
lower bound since the fields counted by $H_{N,2}(d)$ are included
in the definition of $F_N(d)$. Apply (9.1) to every field in that
definition and take the supremum. The upper bound depends only on
$d$ and gives no growth rate in $d$. $\square$
