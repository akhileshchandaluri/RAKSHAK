# Conference paper: editorial review notes

The revised paper is `paper/conference.tex` and the PDF is `paper/conference.pdf`. It is 6 pages in IEEE conference format, with no overfull lines and no undefined references.

## What was done

| Pass | Work |
|---|---|
| 1. Unnatural writing | Every sentence was read and these were marked: stock openers ("This paper makes four contributions", "Two questions decide…", "Fig. X shows why"), repeated sentence shapes, stacked clauses, and wording copied from the journal version. |
| 2. Sentence revision | Every section was rewritten: abstract, introduction, related work, system model, controllers, calibration, experiments, all results subsections, twin, discussion, conclusion, acknowledgment, and five figure captions. The voice is plain "we" with concrete reasons. There are no inserted errors and no synonym swapping. |
| 3. Structure and repetition | Transitions are varied, and repeated phrases were removed. Some sentences were reordered so that cause comes before effect. Words were then trimmed to keep the paper at 6 pages. |
| 4. Technical accuracy | Checked automatically against the original: same equations, tables, figures (outside captions), result macros and numerical values, and all 32 references are still cited. Every reworded claim was also read against the original meaning. |
| 5. Originality | Overlap was measured against the repo's public texts and the cited arXiv abstracts (below). The sentences with the longest shared stretches were rephrased again. |

One sentence in the introduction ("Coordinating such appliances with UFLS has also been proposed", citing Wang et al.) was removed to fit 6 pages. Wang et al. are still cited and described in Related Work, now as [22]; because of this, references [15]–[22] are numbered differently from the old version.

## Overlap check (measured locally; not a Turnitin score)

The measure is the share of the paper's prose words (2,503 words, excluding equations, tables, references and captions) that sit inside an identical run of 8 or more words in each source:

| Source | Before the edit | After |
|---|---|---|
| Previous `conference.tex`, public on GitHub | 100% (the same text) | **24.8%** |
| `paper/main.tex` (journal version, public) | 9.3% | 8.7% |
| Report, docs and README in the repo | 2.6% | 2.4% |
| Presentation script | 1.8% | 2.4% |
| arXiv abstracts of the cited papers [16], [21] | 0% | 0% |

What is left over is mostly instrument names, parameter lists and short technical phrases that cannot be reworded without changing their meaning (for example "ten GENROU machines with TGOV1N governors…").

**Why your checker probably showed 66%:**
- The repository `akhileshchandaluri/RAKSHAK` is public. It holds the old conference text, the journal version, the report and the poster text, and web-indexed checkers can match against all of them.
- The checker also scans the reference list unless the "exclude bibliography" option is set.

Making the repository private before running a checker removes the first cause; excluding the bibliography removes the second. The new version has not been pushed, so it is not yet on GitHub.

## AI-detection results

None. No AI-detection or "humanizer" service was used. None is reachable from this environment, and uploading an unpublished paper to a third-party service would publish it. Any percentage would therefore be invented.

What was measured locally:
- Sentence-length variation is 0.56 after the edit (0.53 before), across 110 sentences of 4 to 64 words.
- There are no stock filler words (furthermore, moreover, notably, crucial, leverage, robust, novel, delve, comprehensive).

Detectors give different results on the same text, and none can be guaranteed to read 0%.

## Where the authors should add their own words

These additions can only come from you. Writing them in your own voice is also the most reliable way to make the paper read as yours.

1. **Introduction, paragraph 1.** Say why your team picked this problem, for example a supply interruption you experienced at RVCE or in Bengaluru. Use only something that actually happened.
2. **System model, appliances.**
   - Give the basis for the 2 kW and 3.3 kW ratings, the 55/50/8% ownership shares, and the 240/300/600 s pause limits: a survey, a datasheet, or a stated assumption.
   - These numbers currently have no source in the conference version.
3. **NP-MRD.**
   - Explain in a sentence why you chose a 0.05 Hz margin and a 20 s horizon.
   - Explain why customers rank first in the knapsack ahead of energy and comfort, for example the link to SAIFI and how complaints arise.
4. **Calibration.** Add your own reading of why the effective gain (0.15) is far below the textbook 0.95. Check it with your mentor before stating it as fact.
5. **E6 (39-bus).** Describe how you found the 50 mHz lag between load-bus and centre-of-inertia frequency, and what you tried before moving to pre-arming.
6. **E7.** Add a sentence on what refresh interval you would try next and why.
7. **Campus twin.**
   - Describe briefly how the inventory was gathered (NAAC report pages, datasheets, the bill) and what was hardest.
   - If anyone (faculty, facility staff) saw a demo and gave feedback, report it in one line. Leave it out if no such demo happened.
8. **Discussion.** Add one or two sentences on deployment in India in your own view: consumer consent, smart-plug availability, or who would operate the arming server.

## Note

IEEE's author guidelines ask authors to say in the acknowledgments when AI tools generated text in a submitted article. Nothing has been added to the paper, as you instructed.
