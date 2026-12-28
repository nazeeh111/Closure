# Register 009 · Which twelve seconds should a radio keep?

A volunteer can retain only one of five clips from a one-minute buffer. Can signal strength alone locate the largest mean absolute second difference of the recorded frequency estimate at a four-second lag? This score cancels constant and linear frequency drift.

A small level may make phase estimates erratic. Multipath cancellation, several transmitters, receiver noise, loss of a dominant component and time-varying propagation all compete. An agreement says which clips are worth inspecting for *this specific variation in estimated frequency*. It does not establish that this variation is atmospheric or predict a future arrival. This test uses a common recording for amplitude and frequency. An independent receiver check would be a stronger, different experiment.

## Historical separation

The measurements come from Kenji Rikitake, JJ1BDX, in Tokyo, Japan, using a GPS-disciplined HamSCI Grape 1 and a USB audio interface for the [2021 December observation campaign](https://hamsci.org/december-2021-eclipse-festival-frequency-measurement). See the [archive and procedure](https://github.com/jj1bdx/hamsci-202112-freqdata/tree/5c9d5be72f7a0df2a1b4e65dfe0a6d04396529a5) and [raw recording metadata](https://doi.org/10.5281/zenodo.5774479). Use only the [pinned measurement tables](tokyo.json). No audio is required. The 10 MHz channel can contain BPM, WWVH and WWV. Do not assign a transmitter or a physical mode.

- Use nominal December 1 and 2 for development. We explored peak and mean absolute changes, clipping rules, reciprocal moments, middle-sample weights, and the lower-envelope choice. Score these days separately and report the results as development.
- December 3–10 are a new block. Retrieve only the eight amplitude tables for issuing choices. Keep the eight frequency files absent locally. Avoid the downstream plots, interpolation products and merged files. Publish this protocol, clock checks, source choices, comparators and hashes under `predictions-009`. Read the public commit, row digest, rule hashes and absence of target labels back before acquiring the frequency files. The archive is public and this split does not demonstrate sole custody.
- Each filename starts shortly before the nominal day. Read the 86,402-row measurement table corresponding to each day as specified in the manifest. Use its original sample ordering, with near-one-second nominal blocks. Validate the timestamp spacing within 0.001 s, an affine table clock within 3 microseconds of the line through the endpoints, and no non-finite data. Compare corresponding window starts exactly. Require all expected rows. Any integrity error or unsupported input invalidates the run. Do not select other dates.
- Exclude the first 12 rows and take exactly 1,439 groups of 60 rows per file. Leave the trailing 50 rows out. The start is an index in the original file. It is usually offset from a UTC minute. Every retained minute gives five disjoint twelve-second clips labelled 0 through 4. Keep all ties, noise and difficult periods. Use the first index in an exact tie. The upstream digital filter and the initial correction to the sample rate can rely on other times. This is an archive replay of a buffer decision.

## A label that avoids a long inverse filter

The [measurement source](https://github.com/jj1bdx/hamsci-202112-freqdata/blob/5c9d5be72f7a0df2a1b4e65dfe0a6d04396529a5/measurement-code/valuedump2.c) averages four successive one-second blocks, with the first block repeated at startup. Let $u_n$ denote a one-second frequency and $F_n$ its trailing four-block mean, in hertz. Then

$$
4(F_n-F_{n-1})=u_n-u_{n-4}.
$$

For each twelve-second clip, take the mean of the absolute second differences at lag four across the four interleaved sequences. In local indices starting at zero, the score is

$$
J=\frac14\sum_{r=0}^3 |u_{r+8}-2u_{r+4}+u_r|
=\sum_{r=0}^3 |(F_{r+8}-F_{r+7})-(F_{r+4}-F_{r+3})|.
$$

The right side uses only local differences of published frequency rows. Compute it in integer microhertz and check the result against floating-point arithmetic. A frequency bias $a+bn$ cancels, including its mean over the trailing window. The quantity has units of Hz and is a change over the given spacing, not a time derivative. The largest of the five values is the target. No frequency labels are used for selection. This observable is blind to a four-block repeating waveform. Even a strong alternating frequency excursion can score zero.

## Selection from strength only

Let $M_n=10^{d_n/20}$ be the mean voltage magnitude after decoding the reported decibels. A constant gain rescales every score equally. The point estimate uses the finite telescoping identity

$$
\widehat A_0=M_0,\qquad
\widehat A_n=\widehat A_{\max(0,n-4)}+4(M_n-M_{n-1}).
$$

The repeated startup follows the actual reducer. Inside each four-row group apply a floor equal to 1% of the published trailing mean on its last row. Use $a_n$ for the larger of that floor and the reconstructed value. Predict the index with the largest

$$
R=\sum_{r=0}^3 (1/a_r+4/a_{r+4}+1/a_{r+8}).
$$

The weights are the squares of the coefficients in a second difference. Small phase errors can scale inversely with the amplitude. We use the first inverse moment as a less extreme alternative to inverse power. This is an empirically chosen priority, not a physical inversion of a reflection layer.

Compare against the weakest average amplitude over twelve seconds, computed by taking the three non-overlapping four-second means. Also report the weakest middle four seconds, weighted inverse amplitude and inverse power using those three means, weakest reconstructed middle sample, weakest reconstructed sample anywhere in the clip, range of four-second means and curvature of inverse power. The last is the absolute second difference across the three reciprocal squared means. Fields in [the driver](tokyo.py) use the same high-score convention or pick the smallest amplitude as applicable. Report each alternative separately.

## Rounding sensitivity

Assume that the upstream file used the published algorithm, with the four-second linear mean rounded to eight decimal places, the decibel value rounded to six and no additional error. Give each decoded $M_n$ an absolute radius $5.0001\times10^{-9}+5.8\times10^{-8}M_n$. Propagate lower and upper bounds through the recurrence. Intersect with nonnegativity and the four-sample sum constraint using the previous three bounded values. Include a small numerical guard. The indicator `certified` means that, using the fixed observed floors and this limited error model, the chosen clip’s minimum priority exceeds the other four maximum priorities by a factor greater than $1+10^{-10}$. No propagation model or physical uncertainty is covered.

On the frequency side allow 21 microhertz per published average for rounding the normalized frequency to eight decimals before the conversion by approximately 4,000 and the result to six decimals. This assumes the published clock conversion and no other errors. Each clip uses 16 terms in absolute-value sums. Require a target margin greater than $2\times16\times21$ microhertz for label stability. Test this strict boundary in integer microhertz. These bounds are about the published numeric processing, not analog accuracy.

## Decisions

The primary analysis uses all **11,512 held minutes**. Require all four conditions.

1. Select the largest $J$ at least 35% of the time. A random uniform choice averages 20%.
2. Exceed both the best constant position chosen separately per day with hindsight and the best common cyclic shift by at least eight percentage points. The latter adds 1, 2, 3 or 4 to all choices modulo five.
3. Beat the weakest twelve-second average level by at least three percentage points.
4. Beat that rule strictly on at least six of eight dates.

For the secondary rounding check require at least 1,000 minutes stable at both ends with at least 50 on each of six or more dates. Require at least 40% correct and at least a two-point advantage over the weakest-mean comparator **on that subset**. The selected clip and winning label must be stable. The comparator stays fixed at its published value. The comparison therefore remains conditional on that baseline. Report insufficient support separately. For a stricter diagnostic predict a higher total hit count than every fixed amplitude comparator. This is a separate decision and can fail even if the primary criteria pass. Report ties and every failed comparison. Comparisons on one receiver and nearby minutes can be dependent. These thresholds are practical effect sizes, not inferential significance tests.

Report the fraction of the sum of all $J$ values inside the selected clips. A 20% volume budget does not imply that all interesting variation survives. Also report the same choice at offsets of one, two and five minutes without wrapping across dates. We do not predict warning skill.

## Replay

```sh
python -m experiments.tokyo trial
python -m experiments.tokyo level
python -m experiments.tokyo issue
SHA=$(git show predictions-009:evidence/tokyo.sha256 | cut -d ' ' -f1)
python -m experiments.tokyo hidden --sha256 "$SHA"
python -m experiments.tokyo score --sha256 "$SHA"
python -m experiments.tokyo check
```

Use `--gh` on each download command for GitHub CLI transport. The released choices, scores, documentation and receiver tools are in the source distribution. A recreation after reveal is not a new blinded trial.
