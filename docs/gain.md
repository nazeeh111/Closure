# Can a changing gain make two lines look like four?

A receiver hearing two paths can produce extra lines without any extra propagation. The [noise and sweep study](echo-method.md) gives an exact example for instantaneous cubic compression. This exploratory calculation allows a broader explanation. Let the two components have arbitrary complex amplitudes, then multiply their sum by a nonnegative real gain with a sinusoidal variation at the beat frequency. We let the amplitude and phase of that variation change from one sweep to another.

The question is whether the resulting **four complex coefficients** can agree with the measured ones to within a given error. Here an error of 0.05 means the length of the change in the whole four-component vector is at most 5% of the length of the measured vector. It differs from allowing 5% of each individual line's amplitude. The tolerances in this study are sensitivity settings. They have not been calibrated to the instruments.

[Examples and bounds](../evidence/gain.json) · [Numerical solver](../src/closure/gain.py) · [Exact arithmetic check](../experiments/gain_exact.py) · [Tests](../tests/test_gain.py)

## The physical alternative

Write $z=\exp(i\omega t)$ for the relative phase of the two components. A common frequency offset can be removed. The two voltages have sum $A+Bz$. Allow a real gain

$$
g(t)=1+h z+\overline{h} z^{-1}, \qquad |h|\leq 1/2 .
$$

The bar means complex conjugation. This restriction ensures that the gain never becomes negative. Its mean is absorbed into $A$ and $B$. The unknown complex number $h$ sets both the depth and the relative phase of the modulation. At an offset $u$ on an ideal linear sweep, the delay of a second copy adds a line separated by the sweep rate times $u$. The model assumes two such constant components over the fitted interval. The gain could be an electronic effect or a feature of the composite signal. It need not be caused by either component.

Multiplying out and reading the coefficients in order of increasing mixed audio frequency gives

$$
m=(\overline h A,\ A+\overline h B,\ B+hA,\ hB).
$$

The coefficients are relative to a single frequency grid. Both a common complex gain and a change in time origin preserve this family. A different choice of origin rotates $h$ as well as the two amplitudes. A sum of four independent lines can produce the very same coefficients. Compatibility cannot establish the two-path interpretation.

## A lower bound and a concrete example

Given the measured complex vector $y$, divide it by its Euclidean norm. For fixed $h$, the model is linear in $A,B$. Let $M$ denote the two columns multiplying them. The matrix of inner products is

$$
M^* M =
\begin{pmatrix} 1+2|h|^2 & 2\overline h \\ 2h & 1+2|h|^2\end{pmatrix}.
$$

Its smallest eigenvalue is $1+2|h|^2-2|h|\geq1/2$. This guarantees a unique least-squares fit at each $h$. The fitted amplitudes have combined norm at most $\sqrt{2}$ because the fitted signal has norm at most one. Changing $h$ by $\Delta h$ changes $M$ by an operator of norm $\sqrt{2}|\Delta h|$. Keeping the old amplitudes and then refitting shows that the optimal residual can change by at most $2|\Delta h|$. This holds in both directions.

The numerical search covers the half-unit disk with recursively divided squares. The centre of a boundary square can be outside the disk. Project it onto the disk. Projection cannot increase its distance to any feasible point in that square. The residual at this trial point gives an upper bound. Subtract twice the half-diagonal to obtain a lower bound, with a small floating-point guard. A final local search improves the example. The lower bound does not depend on that refinement.

## Check a released bracket using integers

The [second calculation](../experiments/gain_exact.py) reads the released decimal coefficients as exact rational numbers. It asks whether a proposed lower bound $r$ holds throughout the disk. With $G=M^*M$ and $v=M^*y$, this is equivalent to

$$
(1-r^2) \det(G)\,\|y\|^2 - v^*\operatorname{adj}(G)v \ \geq\ 0 .
$$

Here $y$ is the original unnormalized vector. The adjugate is the matrix that gives the inverse after division by the determinant. The determinant $1+4|h|^4$ is positive. The left side is a polynomial of degree at most four in the real and imaginary parts of $h$.

1. Clear the denominators and evaluate the polynomial at five equally spaced positions along each coordinate of the enclosing square.
2. Convert those 25 values into the degree-four Bernstein basis in each coordinate, using exact fractions and a common positive integer multiplier. Bernstein basis functions are nonnegative and sum to one. If all coefficients are nonnegative the entire square is safe.
3. Split the remaining squares with de Casteljau subdivision. The midpoint operations use integer sums and multiplication by powers of two. Discard a square only when its closest possible point is strictly outside the disk. If the budget runs out, the checker fails.
4. For the upper bound, evaluate the same polynomial at the stored rational $h$ and verify that the sign is nonpositive and the point is inside the disk. This supplies an explicit fit through the same two-column least-squares calculation.

The check establishes a numerical statement **about the printed coefficients**. The signal processing, peak selection, assumed frequency basis, equipment model and relationship to the ionosphere have separate uncertainties. Changing gain with a richer spectrum, time-varying path amplitudes or filtering can all violate this particular model.

## Run the test

Use the [short exercise](echo-workshop.md) to get `measured.json`, then try

```sh
closure echo-gain measured.json --allowance 0.05 --out fit.json
```

For the 14:13 UTC development example, ten sweeps are matched. Two lack two sufficiently strong outer lines. Of the eight examined, six exclude this model at 5% and two admit it. An unresolved outcome means the bracket crosses your selected tolerance. The CLI returns numerical brackets for the supplied input. The study retains [rational examples](../evidence/gain.json) for its own table, with a common denominator for each field.

From the repository, run the following commands to regenerate the numerical solutions or verify their bounds directly. The second command requires only Python's standard library.

```sh
python -m experiments.gain_study
python -I -S experiments/gain_exact.py
```

The study uses the same retained sweeps as the [signed phase analysis](../experiments/SIDES.md), including the rule requiring four qualifying sweeps per recording. All predictions in the original experiment were frozen before adding this exploratory diagnostic. The diagnostic does not rescore any prediction.
