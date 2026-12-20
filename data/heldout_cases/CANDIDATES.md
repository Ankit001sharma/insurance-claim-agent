# Candidate held-out cases the insurer won (found 20 Dec 2026)

Not test cases yet. Nothing here counts until the owner ticks it and it becomes an HO-*.json file.
Never use these to write prompts or rules.

To check a row: open the source at that page, confirm the insurer won, and confirm the reason was that
hospitalisation was not needed (tests only, possible as an outpatient, or under 24 hours with no exception).
Ombudsman awards are listed by date and page, without the patient's name.

Sources (PDF page numbers):
- **Book A**: https://www.cioins.co.in/GIC/mediclaim/Individual%20Medicalim%20-%20Gen.pdf (337 pages)
- **Book B**: https://www.cioins.co.in/GIC/mediclaim/Individual%20Mediclaim%20-%20General26.pdf (615 pages)
- **Book C**: https://www.cioins.co.in/GIC/groupmediclaim/Group%20Mediclaim-%20Gen27.pdf (24 pages)

## Recommended (12)

| # | Source | Forum, date | Insurer | Facts | Why the insurer won | Watch out for | OK? |
|---|---|---|---|---|---|---|---|
| 1 | [New India v Dr Santokh Singh](https://indiankanoon.org/doc/19808736/) | Punjab State Commission, 29 May 2013 | New India | Lucentis eye injection in an operation theatre, local anaesthesia; shown as admitted about 3 days | Hospitalisation "was not at all required" for the injection | Also relies on the insurer's circular. HO-014 (same drug) went the other way | [ ] |
| 2 | [Star Health v Priya Devi](https://indiankanoon.org/doc/185680980/) | Delhi State Commission, 29 May 2026 | Star Health | Typhoid and UTI, 8 days, normal vitals | Condition did not warrant hospitalisation (Excl 36) | Also relies on alleged fraud by a claims agent | [ ] |
| 3 | [Neelam Chadha v National](https://indiankanoon.org/doc/68483969/) | Delhi District Court (civil suit), 24 Oct 2019 | National | Chest pain, 1 night in CCU; planned angiography refused | Evaluation only, no active treatment (clause 4.10) | Damages also not proved; not a consumer court | [ ] |
| 4 | Book A, p.81-82 | Ombudsman Delhi, 27 Jan 2016 | National | Chest discomfort, known aortic dissection, 1 night, echo and CT | Evaluation only, possible as outpatient (4.19) | | [ ] |
| 5 | Book A, p.227 | Ombudsman Delhi, 22 Mar 2016 | Oriental | Excessive sleepiness and high ammonia, two 3-night stays | Evaluation only, no active treatment | | [ ] |
| 6 | Book A, p.231-232 | Ombudsman Delhi, 18 Mar 2016 | Oriental | Follow-up cystoscopy and biopsy after bladder cancer, 1 night | Diagnostic, no active treatment (4.10) | Insurer had paid the same claim in earlier years | [ ] |
| 7 | Book A, p.50 | Ombudsman Delhi, 26 Nov 2015 | Religare | Joint pains and foot corn removed under local anaesthesia, 1 night | Minor procedure, admission for evaluation; insurer had an expert opinion | | [ ] |
| 8 | Book C, p.13 | Ombudsman Hyderabad, 11 Aug 2017 | New India | Back and knee pain, 4 nights, tests, injections and medicines | Admitted mainly for tests; stay not justified | Some injections were given | [ ] |
| 9 | Book B, p.361-362 | Ombudsman Delhi, 23 Dec 2016 | United India | Bisphosphonate infusions for prostate cancer, same day | Under 24 hours, not on the day-care list; insurer had a medical opinion | Compare HO-012 (chemotherapy, patient won) | [ ] |
| 10 | Book B, p.319 | Ombudsman Delhi, 18 Jan 2017 | National | Unconscious after the wrong medicine, 2.45 am to the evening | Under 24 hours (3.12) | A harsh result: a genuine emergency | [ ] |
| 11 | Book B, p.242 | Ombudsman Bhopal, 8 Dec 2016 | National | Neck pain, cervical spondylolisthesis, 1 night | Diagnostic and evaluation only (4.10, 4.13) | Short award, few facts | [ ] |
| 12 | Book C, p.4 | Ombudsman Bengaluru, 10 May 2017 | United India | Viral fever, age 79, 19.07 to 13.48 next day | Under 24 hours | Short award; a scan elsewhere did not count | [ ] |

Rows 1-3 were read on Indian Kanoon by a page-reading agent; the full PDFs are still needed for data/raw/heldout.
Rows 4-12 were read from the extracted text of the official PDFs.

## Reserves (weaker)

| Source | Why it is weaker |
|---|---|
| Book A, p.9 (Bengaluru, 5 Jan 2016, Oriental) | Tests only, insurer had a medical opinion; but no dates or treatment |
| Book C, p.3 (Bengaluru, 9 May 2017, Apollo Munich, second award) | No active treatment; no diagnosis or dates |
| Book C, p.3 (Bengaluru, 9 May 2017, Apollo Munich, first award) | Naturopathy massages; no dates |
| Book B, p.215 (Bengaluru, 11 Jan 2017, Bharti AXA) | Patient declined admission; mostly about treatment at home |
| Book B, p.247 (Bhopal, 20 Mar 2017, Oriental) | Dengue; lost mainly because hospital records were missing |

## Read and left out
- Insurer lost or won on another ground: Gyan Prakash Roy, Kashmiri Lal Girdhar, Harjinder Singh Sohal, Ganesh
  Chandra Roy, Manmohan Singh, Shikha Nischal, Rajiv Jain, Ajay Gupta, Arun Kumar, Renu Singh, Sukhdeep Bhinder.
- Azad Therval (Maharashtra, 2008): no need for hospitalisation, but the patient was still paid Rs 25,000.
- Book A p.51-52 (vertigo): says "dismissed" but orders room rent to be paid, so the result is unclear.
- Book A p.256 and p.300: decided on altered or doubtful papers. Book B p.307: dental exclusion.

## Effect on the set
With all 12: 13 the patient should win and 14 the insurer should win, so "always contest" falls from 86.7% to 48%.
Risk: patient wins would nearly all be court judgments and insurer wins mostly Ombudsman awards, so the score could
partly reflect the kind of source. Fix: later add a few Ombudsman awards the patient won, from the same books.
