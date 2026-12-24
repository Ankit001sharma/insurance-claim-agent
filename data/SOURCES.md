# Source files to download

Save each file into the folder shown. Keep the original file name, or a short clear one.
Add a row to the table at the bottom for anything else you download.

## data/raw/regulations/
1. IRDAI Master Circular on Health Insurance Business, 29 May 2024
   (IRDAI/HLT/CIR/PRO/84/5/2024): https://irdai.gov.in/document-detail?documentId=4942918
2. IRDAI Guidelines on Standardization in Health Insurance (standard definitions, including "Hospitalization").
   Copy found here: https://www.ibai.org/storage/media/latest_update/guidelines-on-standardization-in-health-insurance-2016_17012024-114900.pdf
   (also check irdai.gov.in for the current consolidated version).
3. Insurance Ombudsman Rules 2017 (as amended 9 Nov 2023): https://www.cioins.co.in/OmbudsmanRules2017
4. IRDAI order against Star Health dated 20 Nov 2026 (IRDAI/E&C/ORD/MISC/153/11/2026).
   Copy: https://www.livelaw.in/pdf_upload/2026/11/21/final-order-in-the-matter-of-star-health-and-allied-insurance-co-ltd-20112026-713438.pdf
   (official copy on irdai.gov.in under orders)
5. IRDAI Master Circular on Protection of Policyholders' Interests 2024, 5 Sep 2024
   (IRDAI/PP&GR/CIR/MISC/117/9/2024): https://irdai.gov.in/web/guest/document-detail?documentId=5625747
   (the "English" file). The 14-day limit for the insurer to resolve a complaint, and the Bima Bharosa option.

## data/raw/awards/
Monthly health award PDFs from the Council for Insurance Ombudsmen: https://www.cioins.co.in
Awards page: https://cioins.co.in/Awards (choose the Health tab and a month). Known example:
https://www.cioins.co.in/AwardsMonthwise/Apr2021/Health_individual%20April%202021.pdf
Aim for 6-10 monthly files from 2021 onwards, from different offices if possible.
That should give 30+ "hospitalisation not required" cases.

## data/raw/policies/
Start with Star Comprehensive Insurance Policy: on https://www.starhealth.in open the product page
and download the latest "Policy Wordings" PDF (2025 version, UIN SHAHLIP26044V092526).
Older official copy for comparison: https://web.starhealth.in/sites/default/files/policy-clauses/star-comprehensive-policy-clause-v2.pdf
Optional later: one plan each from Care, Niva Bupa or HDFC Ergo.

## Downloaded
| File | Folder | Source | Downloaded | Effective date |
|---|---|---|---|---|
| irdai-master-circular-health-2024-05-29.pdf | regulations | irdai.gov.in documentId=4942918 | 9 Dec 2026 | 29 May 2024 |
| irdai-order-star-health-2026-11-20.pdf | regulations | livelaw.in copy of IRDAI order | 9 Dec 2026 | 20 Nov 2026 |
| ombudsman-rules-2017-amended-2023-11-09.pdf | regulations | cioins.co.in | 9 Dec 2026 | 9 Nov 2023 |
| irdai-standardization-guidelines-2016.pdf | regulations | ibai.org copy (reference only) | 9 Dec 2026 | 29 Jul 2016 |
| ombudsman-mediclaim-book13-2010.pdf | awards | cioins.co.in/GIC/mediclaim/Mediclaim-Book13.pdf | 9 Dec 2026 | awards c. 2010 |
| irdai-mc-policyholders-2024-09-05.pdf | regulations | irdai.gov.in documentId=5625747, reduced copy (below) | 24 Dec 2026 | 5 Sep 2024 |
| star-comprehensive-policy-v24-2025.pdf | policies | starhealth.in Downloads > Policy Clause (UIN SHAHLIP26044V092526) | 9 Dec 2026 | 2025 |

## Notes
- cioins.co.in no longer publishes monthly award lists (downloads now need the complainant's OTP).
  Its older award books still download directly (checked 20 Dec 2026): see data/heldout_cases/CANDIDATES.md.
- Extra test cases: consumer court judgments from indiankanoon.org
  (search "hospitalisation was not required" insurance consumer).
- irdai-mc-policyholders-2024-09-05.pdf is a reduced copy: the official file is a 91.4 MB colour scan
  (SHA-256 e233e1fcdff89198bd42b46f7fd38ba58b6757c008bfc40201a49769c8c06fe9), too big for git. Made with
  `python scripts/shrink_pdf.py OFFICIAL.pdf data/raw/regulations/irdai-mc-policyholders-2024-09-05.pdf
  --keep 1,21-37,50-62 --check-against`: same 109 pages and page numbers, same text layer (checked), only the
  page pictures made greyscale and smaller. Only pp 1, 21-37 (health) and 50-62 (insurers' duties) are indexed
  (documents.json skip_pages). The text is the scan's own OCR, so it has slips such as "IRDAl" for "IRDAI":
  quote around them.
