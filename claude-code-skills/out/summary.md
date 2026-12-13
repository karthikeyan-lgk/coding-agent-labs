# Skills cost runs

Request = input + cache read + cache write.

| run | skills | first request of each turn | calls | tokens (all requests) | cost $ | Skill used at turn |
|---|---|---|---|---|---|---|
| r1_all_1 | all | 19,539 · 20,118 · 20,567 · 21,720 · 22,772 · 23,678 | 16 | 350,452 | 0.236 | - |
| r1_all_2 | all | 19,538 · 20,086 · 20,497 · 21,686 · 22,730 · 23,887 | 15 | 326,990 | 0.228 | - |
| r1_allhidden_1 | all | 16,736 · 17,312 · 17,748 · 18,953 · 20,026 · 21,578 | 16 | 307,825 | 0.213 | - |
| r1_allhidden_2 | all | 16,737 · 17,283 · 17,730 · 18,823 · 19,836 · 20,939 | 15 | 283,986 | 0.193 | - |
| r1_base_1 | builtin | 16,729 · 17,287 · 17,738 · 18,893 · 19,965 · 21,201 | 15 | 285,623 | 0.185 | - |
| r1_base_2 | builtin | 16,731 · 17,274 · 17,727 · 18,892 · 19,943 · 21,142 | 15 | 285,279 | 0.200 | - |
| r1_none_1 | none | 13,392 · 13,964 · 14,367 · 15,450 · 16,465 · 17,737 | 15 | 234,105 | 0.166 | - |
| r1_none_2 | none | 13,393 · 13,971 · 14,376 · 15,961 · 17,012 · 18,191 | 15 | 238,052 | 0.169 | - |
| r1_one_1 | pdf | 16,894 · 17,455 · 17,873 · 18,934 · 19,917 · 21,033 | 15 | 285,787 | 0.193 | - |
| r1_one_2 | pdf | 16,895 · 17,441 · 17,872 · 18,968 · 19,976 · 21,163 | 15 | 286,351 | 0.196 | - |
| r1_ten_1 | algorithmic-art+brand-guidelines+canvas-design+docx+frontend-design+mcp-builder+pdf+pptx+skill-creator+xlsx | 18,302 · 18,886 · 19,376 · 20,566 · 21,623 · 22,830 | 16 | 332,421 | 0.227 | - |
| r1_ten_2 | algorithmic-art+brand-guidelines+canvas-design+docx+frontend-design+mcp-builder+pdf+pptx+skill-creator+xlsx | 18,300 · 18,872 · 19,274 · 20,475 · 21,504 · 22,611 | 15 | 308,451 | 0.214 | - |
| r2_hk_base_1 | builtin | 17,477 · 18,061 · 18,503 · 20,210 · 21,367 · 23,197 | 15 | 304,962 | 0.007 | - |
| r3_ask_1 | pdf | 16,897 · 17,428 · 17,621 · 18,031 · 19,241 · 20,296 · 21,739 | 17 | 329,194 | 0.218 | - |
| r3_ask_2 | pdf | 16,895 · 17,424 · 17,564 · 17,970 · 19,197 · 20,243 · 21,361 | 16 | 306,571 | 0.206 | - |
| r3_askbig_1 | skill-creator | 16,836 · 17,423 · 17,555 · 17,964 · 19,115 · 20,170 · 21,420 | 17 | 327,126 | 0.216 | - |
| r3_askbig_2 | skill-creator | 16,838 · 17,402 · 17,599 · 18,015 · 19,180 · 20,239 · 21,522 | 16 | 307,212 | 0.211 | - |
| r3_use_1 | pdf | 16,896 · 20,905 · 21,020 · 21,440 · 22,528 · 23,510 · 24,545 | 16 | 353,011 | 0.234 | - |
| r3_use_2 | pdf | 16,894 · 20,914 · 21,029 · 21,463 · 22,614 · 23,642 · 24,811 | 16 | 354,879 | 0.242 | - |
| r3_usebig_1 | skill-creator | 16,837 · 28,393 · 28,482 · 28,945 · 30,007 · 30,989 · 32,166 | 16 | 458,145 | 0.317 | - |
| r3_usebig_2 | skill-creator | 16,837 · 28,393 · 28,484 · 28,947 · 30,483 · 31,536 · 32,809 | 16 | 462,837 | 0.327 | - |
| r4_docx_with_1 | docx | 17,089 | 12 | 269,097 | 0.266 | [1] |
| r4_docx_with_2 | docx | 17,089 | 18 | 424,374 | 0.320 | [1] |
| r4_docx_with_3 | docx | 17,089 | 13 | 302,640 | 0.262 | [1] |
| r4_docx_without_1 | builtin | 16,810 | 5 | 105,833 | 0.181 | - |
| r4_docx_without_2 | builtin | 16,807 | 6 | 135,656 | 0.226 | - |
| r4_docx_without_3 | builtin | 16,809 | 6 | 129,679 | 0.201 | - |
| r4_pdf_with_1 | pdf | 16,986 | 4 | 81,779 | 0.137 | [1] |
| r4_pdf_with_2 | pdf | 16,988 | 7 | 150,125 | 0.183 | [1] |
| r4_pdf_with_3 | pdf | 16,987 | 4 | 81,769 | 0.138 | [1] |
| r4_pdf_without_1 | builtin | 16,823 | 4 | 72,034 | 0.111 | - |
| r4_pdf_without_2 | builtin | 16,821 | 5 | 91,446 | 0.121 | - |
| r4_pdf_without_3 | builtin | 16,823 | 5 | 91,193 | 0.120 | - |
| r4_xlsx_with_1 | xlsx | 17,227 | 7 | 155,450 | 0.197 | [1] |
| r4_xlsx_with_2 | xlsx | 17,227 | 7 | 152,981 | 0.184 | [1] |
| r4_xlsx_with_3 | xlsx | 17,225 | 7 | 157,019 | 0.209 | [1] |
| r4_xlsx_without_1 | builtin | 16,901 | 4 | 72,104 | 0.125 | - |
| r4_xlsx_without_2 | builtin | 16,901 | 5 | 92,717 | 0.150 | - |
| r4_xlsx_without_3 | builtin | 16,902 | 6 | 110,522 | 0.154 | - |

| arm | runs | median first request of turn 1 |
|---|---|---|
| r1_all | 2 | 19,538 |
| r1_allhidden | 2 | 16,736 |
| r1_base | 2 | 16,730 |
| r1_none | 2 | 13,392 |
| r1_one | 2 | 16,894 |
| r1_ten | 2 | 18,301 |
| r2_hk_base | 1 | 17,477 |
| r3_ask | 2 | 16,896 |
| r3_askbig | 2 | 16,837 |
| r3_use | 2 | 16,895 |
| r3_usebig | 2 | 16,837 |
| r4_docx_with | 3 | 17,089 |
| r4_docx_without | 3 | 16,809 |
| r4_pdf_with | 3 | 16,987 |
| r4_pdf_without | 3 | 16,823 |
| r4_xlsx_with | 3 | 17,227 |
| r4_xlsx_without | 3 | 16,901 |

Part 4: did the matching skill change the result? (graded by r4/tools/grade.py)

| task | arm | passed | median tokens | median calls | median s | Skill tool used |
|---|---|---|---|---|---|---|
| docx | with | 3/3 | 302,640 | 14 | 47.5 | 3/3 |
| docx | without | 3/3 | 129,679 | 6 | 30.5 | 0/3 |
| pdf | with | 3/3 | 81,779 | 5 | 14.3 | 3/3 |
| pdf | without | 3/3 | 91,193 | 5 | 15.7 | 0/3 |
| xlsx | with | 3/3 | 155,450 | 9 | 30.1 | 3/3 |
| xlsx | without | 3/3 | 92,717 | 5 | 27.3 | 0/3 |
