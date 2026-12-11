# Test cases for owner review

Source: data/raw/awards/ombudsman-mediclaim-book13-2010.pdf (Ombudsman awards, 2010). Open the PDF at the page shown,
read the award, and tick the box if the JSON in data/cases/ matches it. Then set "checked_by_owner": true.

Outcomes: allowed 5, unclear 1, mediated 1, dismissed 14, partly_allowed 5
Ground types: under_24_hours 6, not_necessary 8, evaluation_only 6, opd_treatment 6

Claude verified all 26 on 9 Dec 2026 (facts string-matched to the PDF, outcomes re-read). Fixed: HNR-021, 023, 024 (therapy dates were stored as admissions).
Owner decided 10 Dec 2026: HNR-003 = allowed (source typo), HNR-022 = dismissed. Both checked_by_owner.

Exclude from win/loss scoring: HNR-004 (mediated), HNR-021 (wrong stated reason).

| Case | Office | Insurer | Page | Ground | Outcome | Deciding factor | Checked |
|---|---|---|---|---|---|---|---|
| HNR-001 | Ahmedabad | Oriental | p.10 | under_24_hours | allowed | Doctor's certificate that the procedure was surgical, not OPD; advancement of medical tech | [ ] |
| HNR-002 | Ahmedabad | New India | p.115 | not_necessary | allowed | Insurer produced no medical opinion that hospitalisation was not required; admission was o | [ ] |
| HNR-003 | Ahmedabad | New India | p.16 | under_24_hours | allowed | Surgery under spinal anaesthesia; stay over 24 hours (source typo resolved by owner) | [x] |
| HNR-004 | Ahmedabad | United India | p.19 | not_necessary | mediated | Settled by mediation | [ ] |
| HNR-005 | Ahmedabad | Oriental | p.22 | evaluation_only | dismissed | Only 3 consultations in 7 days; treatment was eye drops and tablets, possible as OPD | [ ] |
| HNR-006 | Ahmedabad | Oriental | p.67 | opd_treatment | allowed | Doctor's certificate; insurer never told the policyholder about its internal circular (bre | [ ] |
| HNR-007 | Ahmedabad | National | p.70 | opd_treatment | dismissed | Treating doctor's own certificate showed OPD treatment without hospitalisation | [x] |
| HNR-008 | Ahmedabad | United India | p.87 | not_necessary | dismissed | No medical advice for admission; OPD prescription the day before; all tests normal | [ ] |
| HNR-009 | Ahmedabad | United India | p.90 | under_24_hours | partly_allowed | Life-saving emergency treatment shortened by advances in technique; physician's certificat | [ ] |
| HNR-010 | Ahmedabad | HDFC ERGO | p.91 | opd_treatment | dismissed | Independent medical opinion; OT register contradicted doctor's certificate; discharge date | [ ] |
| HNR-011 | Ahmedabad | United India | p.92 | not_necessary | dismissed | Treatment was oral and possible on OPD basis | [ ] |
| HNR-012 | Ahmedabad | United India | p.102 | not_necessary | dismissed | No doctor advised admission; procedures did not need hospitalisation | [ ] |
| HNR-013 | Ahmedabad | United India | p.103 | not_necessary | dismissed | Records showed hospitalisation was not necessary | [ ] |
| HNR-014 | Bhopal | National | p.129 | evaluation_only | partly_allowed | Fracture treatment payable; long stay for nursing care excluded | [ ] |
| HNR-015 | Chennai | United India | p.150 | not_necessary | dismissed | Discharge summary showed abscess, not accident; under 24 hours | [ ] |
| HNR-016 | Chennai | National | p.161 | evaluation_only | dismissed | Discharge summary and cashless request show admission was for evaluation only | [ ] |
| HNR-017 | Chennai | National | p.167 | opd_treatment | dismissed | No hospitalisation at all; outside the post-hospitalisation period | [ ] |
| HNR-018 | Delhi | United India | p.172 | evaluation_only | allowed | Admitted for treatment; investigations were part and parcel of treatment | [ ] |
| HNR-019 | Delhi | Oriental | p.175 | not_necessary | allowed | Emergency admission on doctor's advice; the patient must act on the doctor's advice | [x] |
| HNR-020 | Hyderabad | Oriental | p.252 | evaluation_only | dismissed | D&C here was diagnostic, with no active line of treatment | [ ] |
| HNR-021 | Hyderabad | Royal Sundaram | p.266 | under_24_hours | partly_allowed | Insurer's reason was wrong, but claim failed the 24-hour rule and the clinic was not a hos | [ ] |
| HNR-022 | Hyderabad | New India | p.270 | evaluation_only | dismissed | Discharge summary said admission was for evaluation; no evidence for the claimed injection | [x] |
| HNR-023 | Hyderabad | Royal Sundaram | p.273 | under_24_hours | dismissed | Policy requires 24-hour in-patient stay and QMR is not a listed exception | [ ] |
| HNR-024 | Mumbai | Oriental | p.294 | opd_treatment | dismissed | EECP is outpatient and unproven in India; but other expenses (angiography, echo) to be exa | [ ] |
| HNR-025 | Mumbai | United India | p.295 | under_24_hours | partly_allowed | Doctor's advice and IV cardiac drugs justified admission; 85% paid because stay was 21 hou | [x] |
| HNR-026 | Mumbai | New India | p.302 | opd_treatment | partly_allowed | Advance in medical technology, but doctors divided on inpatient vs outpatient; cost shared | [ ] |
