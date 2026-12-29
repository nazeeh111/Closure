# What a short noise burst can tell us about an echo

A letter repeated after a delay can be heard twice. If the repetitions overlap, the spectrum can instead have a sequence of peaks and dips. This study compares two ways of measuring the overlap in the same [HamSCI sounder transmissions](https://doi.org/10.5281/zenodo.17326808). A burst of known noise comes first. Later, the frequency of a test tone rises steadily. The technical question is whether a prediction using only the early noise agrees with a measurement using those later sweeps.

[Protocol and prior access](../experiments/ECHO.md) · [Noise measurement](../src/closure/echoes.py) · [Sweep measurement](../src/closure/sweeps.py) · [Tests](../tests/test_echoes.py)

## Compare the receiver with itself

Break 1.92 s of noise into ten 192 ms frames. Let $X_j(k)$ be the Fourier coefficient of frame $j$ in the reference waveform and $Y_j(k)$ the corresponding received coefficient. We correct a single tuning offset measured on the earlier tone. Each frame uses a square-root Hann window. The transform has 2,048 points at 8,000 samples/s. We retain the first 800 bins with a smooth band weight $w(k)$ that vanishes outside 360–2,820 Hz.

Estimate the response in each frame using

$$
H_j(k) = w(k) \frac{Y_j(k)X_j(k)^*}{|X_j(k)|^2+0.04\,\mathrm{mean}_k |X_j(k)|^2}.
$$

The star means complex conjugation. A small positive term limits amplification near gaps in the reference spectrum. Compare each of the first five frames with the frame 0.96 s later,

$$
Q_j(k) = H_j(k)H_{j+5}(k)^*.
$$

Suppose a common complex frequency response $B(k)$ affects both estimates multiplicatively. Its contribution to the product is $|B(k)|^2$. The unknown phase disappears, while the amplitude still weights the comparison. In particular a fixed group delay drops out. This is an exact property of that model. Finite windows, mistuned signals, clipping, moving rays and clock stretch can break the premise. A static multipath response cancels in phase too.

## Discard the symmetric part

For any stack of rows, normalize each to unit spectral norm and take its inverse transform. Let $z_j(t)$ denote the resulting complex delay profile. Pick $s$ at the strongest average power in the search window. The phase-referenced profile is

$$
C(u)=\frac{\sum_j z_j(s+u)z_j(s)^*}{\sum_j |z_j(s)|^2}.
$$

For the stack of $Q$ rows, measure $M(u)=|C(u)-C(-u)^*|$. A real spectrum multiplied by a constant complex factor and a common linear phase has conjugate symmetry about its true delay after this referencing. The subtraction removes it when centred there. A change in the relative contribution of two echoes can leave a peak in $M$ at their separation. The early prediction uses its largest value in a specified range. The reported step of 15.625 microseconds comes from zero padding. It does not create new spectral information.

For example, consider two responses $1+a\exp(-i\omega\tau)$ and $1+b\exp(-i\omega\tau)$ with real amplitudes. Their product after conjugating the second is

$$
1+ab+a\exp(-i\omega\tau)+b\exp(i\omega\tau).
$$

Opposite delays have unequal coefficients when $a\ne b$. When $a=b$, the signal still has two paths but the phase test can miss them entirely. Conversely a change in receiver filtering can create asymmetry without a new ray. A folded-power control adds the powers at both signs of the lag. A second control uses the autocorrelation of received noise without the reference. We score all on the same eligible files.

To ask whether a **particular receiving chain** has a repeatable shape, compute $C$ directly on $H$ before the product. Retain the complex difference $C(u)-C(-u)^*$ at $u=687.5$ microseconds. The choice of lag came from development recordings. We predict its value on a different band and compare with two different sites using the same transmitter. This statistical signature does not separate the transmitter, radio, antenna, sampled region and processing.

## A continuous bound independent of the chosen centre

A large mirrored difference might come from a slightly misplaced origin. We therefore ask how well each whole spectrum fits *any* delay and phase with an arbitrary real gain at each frequency. Gains can even be negative. For a nonzero row $q$ let $E=\sum_k|q_k|^2$. Its smallest squared residual as a fraction of measured energy is

$$
\min_{\alpha,\beta,\,a_k\in\mathbb R}
\frac{\sum_k |q_k-a_k e^{i(\alpha+k\beta)}|^2}{E}
=
\frac12 \left(1-\max_\theta
\frac{|\sum_k q_k^2 e^{-ik\theta}|}{E}\right).
$$

Rotate by the candidate phase and slope. The optimum $a_k$ is the real part of the rotated coefficient. The squared error is the squared imaginary part. Using $(\operatorname{Im} z)^2=(|z|^2-\operatorname{Re} z^2)/2$, choosing the constant phase to align the sum and setting $\theta=2\beta$ gives the formula. The maximum covers a whole period. Multiplication of a row by a nonzero complex scalar or a phase ramp does not change the exact minimum.

The gridded maximum $m$ gives an upper bound $(1-m)/2$ for the fraction. Let $\sigma_k^2$ be the variance of bin index under weights $|q_k|^2/E$. For $N$ equally spaced angles, subtract

$$
\frac{\pi^2\sigma_k^2}{4N^2}
$$

from that upper bound to get a lower bound, clipped to zero. To see this, multiply the normalized sum by a phase ramp removing its mean index. Apply a constant phase so its value at a maximum is positive real. The real part has zero first derivative there, and its second derivative has magnitude at most the variance at every angle. Taylor's bound over at most $\pi/N$ radians proves the claim. The implementation uses 16,384 angles and a small floating-point guard. It reports the mean of the five lower and upper limits, allowing **different** nuisance phases and slopes on every pair.

The square root of the lower limit bounds the fractional change in the normalized spectra required to explain them all by this class. Noise and errors in the reference alignment can supply some or all of that change. It is not a fractional power assigned to ionospheric motion. The [tests](../tests/test_echoes.py) independently fit the real axis using a two-dimensional eigenvalue calculation and a much denser slope grid.

## Why counting lines can count false echoes

A linear sweep of slope $K$ arrives with delay $\tau$. Mixing out the reference sweep leaves a frequency $-K\tau$ plus any Doppler and tuning offsets. A common tuning offset cancels between two components. For $K=10,000$ Hz/s, 1 Hz of *differential* frequency error biases the delay by 100 microseconds.

Here is an exact ambiguity on the overlap of two ideal sweeps. Write the mixed signal as $u=A+Bq$ with $q=e^{i\omega t}$. Under a cubic response $v=u(1-g|u|^2)$, the coefficients of powers of $q$ are

| Index | Coefficient |
|---:|---|
| −1 | $-g A^2 B^*$ |
| 0 | $A[1-g(|A|^2+2|B|^2)]$ |
| 1 | $B[1-g(2|A|^2+|B|^2)]$ |
| 2 | $-g B^2 A^*$ |

The same four complex coefficients can be produced by four linear copies on this interval. Each line can be assigned a delay and a complex gain, with an arbitrary common time origin. The sweep alone cannot distinguish the constructions. The ends of finite sweeps, other waveforms or controlled gain changes can supply additional information.

Assume $g>0$ and both bracketed factors positive. Write the four measured phasors as $c_{-1},c_0,c_1,c_2$. Both $c_{-1}c_1(c_0^*)^2$ and $c_2 c_0(c_1^*)^2$ then have negative real phase factors. The negative cosine of each product's phase is one. Common gain phase and a time-origin shift cancel. A further necessary relation for magnitudes $p,x,y,r$ in that order is $r(x+r)=p(y+p)$. Phase agreement alone cannot prove the cubic model. Physically related paths or a different nonlinearity can agree in phase too. We jointly fit the four lines and compare phase agreement to pairing outer lines with another sweep's relative phase. Line selection and limited signal strength affect both scores.

## Translating a delay to a competing physical geometry

For ground range $D$, Earth radius $R$ and virtual height $h$, assume $n$ equal hops with their reflections on a concentric sphere. A straight segment between the ground and its reflection point subtends $D/(2nR)$. The total length in kilometres is

$$
L_n(D,h)=2n\sqrt{h^2+4R(R+h)\sin^2(D/(4nR))}.
$$

Travel time differences are differences of lengths divided by the vacuum speed of light. Three choices are $L_2-L_1$, $L_3-L_1$ and $L_1(D,h)-L_1(D,105\ \mathrm{km})$. With one separation and a free $h$ all three can fit the short path. At other ground ranges they need not agree. At one site changing frequency alone cannot separate these frequency-independent geometric predictions. A real ionosphere can have strong frequency dependence. An ionosonde supplies another quantity, the altitude of peak F2 electron density. A virtual-height model need not equal it even if the echo assignment is correct.

## Research context

On 29 December 2026 we checked the [published experiment](https://doi.org/10.3389/fspas.2026.1723511), [software and data](https://github.com/HamSCI/HF-TDOA-Frontiers-2025/tree/9466da06373a72e7c431eecc7589f47f90f875a8), [HF sounding review](https://pmc.ncbi.nlm.nih.gov/articles/PMC7273218/), [NOAA ionogram documentation](https://data.ngdc.noaa.gov/instruments/remote-sensing/active/profilers-sounders/ionosonde/documentation/Ionospheric_Digital_Database_Documentation.pdf) and [two-tone intermodulation phase work](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=31682). The search covered public web and journal records for HF chirp and noise sounding, channel response calibration, multipath modes and phase coupling. It was targeted and English-language, without a systematic priority search.

The transmitted sequence, earlier delay measurements and physical interpretation belong to the original investigators. The comparison here combines two halves of a received noise burst, explicit limits on linear-phase explanations, an early prediction of later sweeps and a test of transfer to other paths. It does not presume priority for the individual methods.
