# Soft Skills Assessment: Scientific Methodology and Validation Summary

*For stakeholder meetings and conference use. Technical detail: [soft-skills.md](soft-skills.md).*

## What we measure

Eight universal soft skills, each anchored to the U.S. Department of Labor's O*NET Content Model:
Listening & Social Perceptiveness, Collaboration & Coordination, Conflict & Negotiation, Problem Solving &
Judgment, Dependability & Accountability, Integrity & Ethical Judgment, Composure & Adaptability, and Initiative &
Leadership. Each maps to named O*NET Skills (e.g. 2.B.1.d Negotiation) or Work Styles (e.g. 1.D.3.d Integrity) and
has behavioural descriptions for three levels: Beginner, Intermediate and Advanced.

## How we measure it

**Construct-focused, context-independent situational judgment tests (SJTs).** Each item describes a common
workplace dilemma (a missed handoff, pressure to bend a rule, conflicting priorities) written without industry
language, so it reads the same for an engineer, an HR specialist or a crane operator. Research on implicit trait
policies shows that such items measure general knowledge about which behaviours are effective, knowledge that
applies across jobs (Motowidlo, Hooper & Jackson, 2006; Motowidlo et al., 2016; Lievens & Motowidlo, 2016).
One bank of items therefore serves every role.

**Knowledge-based instructions.** Employees rank four actions from most to least effective, rather than saying
what they would do. Knowledge instructions are harder to fake than behavioural instructions (Nguyen, Biderman &
McDaniel, 2005; McDaniel et al., 2007).

**Four actions per item on a known effectiveness scale:** optimal, acceptable but partial, passive or
over-controlling, and counterproductive. Weaker actions are written to sound reasonable, and all four are of
similar length and tone, so the best answer cannot be spotted by style.

## How we score it

- **Kendall's tau rank correlation** between the employee's ranking and the expert key, converted to 0-100. A
  random ranking scores 50 on average, so the level thresholds sit well above chance.
- **Serious mistakes cost more:** ranking a counterproductive action among the best loses more points than swapping the
  two best actions.
- **Levels** per skill come from transparent rules on these scores (published in the technical documentation).
  Answers no better than chance give "not shown" instead of a level.
- **Feedback** names the observed pattern (for example, a consistent preference for avoiding conflict), why it
  matters, and three concrete workplace habits. The text comes from a fixed, reviewed library, so the same answers
  always produce the same feedback.

## How the required level for a role is set

Not by opinion. Each position is matched to an O*NET occupation. O*NET's ratings of how much of each skill the
occupation requires are compared with all other O*NET occupations: the lowest third needs Beginner, the middle third
Intermediate, the highest third Advanced. HR can see and correct the matched occupation.

The test covers the four skills the job needs most compared with other jobs; the next test covers the other four.

## How we establish validity

| Layer | What | Standard |
|---|---|---|
| 1. Automated review | Every item is checked for length, reading level, length balance between actions, jargon, idioms, gendered language and answer cues | Items that fail are rewritten before anyone sees them |
| 2. Expert review | 3-5 independent HR professionals and managers rank each item's actions without seeing the key, in a shuffled order | Kendall's W >= 0.70 **and** the experts' consensus agrees with the key on the best and worst action |
| 3. Pilot analysis | Real employee results | Cronbach's alpha, McDonald's omega, item-total correlations and option choice rates; weak items are revised or retired |

Items are written with the help of a large language model and an adversarial review step. **LLM writing is not
treated as validation:** only expert review (layer 2) is.

## Limits we state openly

- Results show how well a person **recognises** effective behaviour; they do not observe actual behaviour on the job.
- With two situations per skill, the result is a rough measure. Use it together with the manager's judgement, not on its
  own for promotion, pay or termination decisions.
- The situations have passed layer 1. **Layer 2 (expert review) is still to be done**, so the test must not be called
  validated yet. Level thresholds come from a simulation and will be adjusted with real results.
- The test is in English only for now.

## References

- Christian, M. S., Edwards, B. D., & Bradley, J. C. (2010). Situational judgment tests: Constructs assessed and a
  meta-analysis of their criterion-related validities. *Personnel Psychology, 63*(1), 83-117.
- Kendall, M. G., & Babington Smith, B. (1939). The problem of m rankings. *Annals of Mathematical Statistics,
  10*(3), 275-287.
- Lievens, F., & Motowidlo, S. J. (2016). Situational judgment tests: From measures of situational judgment to
  measures of general domain knowledge. *Industrial and Organizational Psychology, 9*(1), 3-22.
- McDaniel, M. A., Hartman, N. S., Whetzel, D. L., & Grubb, W. L. (2007). Situational judgment tests, response
  instructions, and validity: A meta-analysis. *Personnel Psychology, 60*(1), 63-91.
- McDonald, R. P. (1999). *Test theory: A unified treatment.* Lawrence Erlbaum.
- Motowidlo, S. J., Hooper, A. C., & Jackson, H. L. (2006). Implicit policies about relations between personality
  traits and behavioral effectiveness in situational judgment items. *Journal of Applied Psychology, 91*(4), 749-761.
- Motowidlo, S. J., Ghosh, K., Mendoza, A. M., Buchanan, A. E., & Lerma, M. N. (2016). A context-independent
  situational judgment test to measure prosocial implicit trait policy. *Human Performance, 29*(4), 331-346.
- National Center for O*NET Development. *O*NET Content Model* and *O*NET Database*. U.S. Department of Labor,
  Employment and Training Administration. Used under CC BY 4.0.
- Nguyen, N. T., Biderman, M. D., & McDaniel, M. A. (2005). Effects of response instructions on faking a situational
  judgment test. *International Journal of Selection and Assessment, 13*(4), 250-260.
- Whetzel, D. L., & McDaniel, M. A. (2009). Situational judgment tests: An overview of current research. *Human
  Resource Management Review, 19*(3), 188-202.
