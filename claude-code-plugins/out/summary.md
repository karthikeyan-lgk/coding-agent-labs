# Plugins cost runs

Request = input + cache read + cache write. OTel = Claude Code's own export; hidden reviews = security-guidance's log.

| run | plugins | first request of each turn | calls (OTel) | tokens (OTel) | cost $ (OTel) | hidden reviews | their tokens | their est. $ | skill/agent used |
|---|---|---|---|---|---|---|---|---|---|
| all_1 | all | 25,692 · 26,245 · 26,971 · 28,120 · 29,166 · 30,354 | 16 | 449,586 | 0.308 | 4 | 64,226 | 0.034 | - |
| all_2 | all | 25,692 · 26,247 · 26,675 · 28,272 · 29,267 · 30,497 | 15 | 422,443 | 0.298 | 4 | 64,230 | 0.034 | - |
| fd_1 | frontend-design | 21,253 · 21,795 · 22,224 · 23,404 · 24,446 · 25,450 | 15 | 352,253 | 0.247 | 0 | 0 | 0.000 | - |
| fd_2 | frontend-design | 21,250 · 21,820 · 22,226 · 23,372 · 24,446 · 25,723 | 15 | 353,100 | 0.250 | 0 | 0 | 0.000 | - |
| hud_1 | claude-hud | 21,270 · 21,826 · 22,289 · 23,485 · 24,562 · 25,785 | 15 | 354,177 | 0.253 | 0 | 0 | 0.000 | - |
| hud_2 | claude-hud | 21,268 · 21,830 · 22,266 · 23,401 · 24,373 · 25,604 | 15 | 352,512 | 0.246 | 0 | 0 | 0.000 | - |
| none_1 | none | 21,174 · 21,743 · 22,160 · 23,242 · 24,258 · 25,399 | 16 | 375,309 | 0.233 | 0 | 0 | 0.000 | - |
| none_2 | none | 21,174 · 21,739 · 22,183 · 23,251 · 24,233 · 25,414 | 15 | 350,579 | 0.242 | 0 | 0 | 0.000 | - |
| prt_1 | pr-review-toolkit | 23,349 · 23,914 · 24,361 · 25,504 · 26,541 · 27,770 | 15 | 384,699 | 0.272 | 0 | 0 | 0.000 | - |
| prt_2 | pr-review-toolkit | 23,352 · 23,917 · 24,350 · 25,420 · 26,422 · 27,523 | 15 | 383,008 | 0.263 | 0 | 0 | 0.000 | - |
| sg_1 | security-guidance | 21,177 · 21,751 · 22,237 · 23,308 · 24,283 · 25,346 | 15 | 350,841 | 0.240 | 4 | 64,228 | 0.105 | - |
| sg_2 | security-guidance | 21,179 · 21,727 · 22,186 · 23,250 · 24,250 · 25,488 | 15 | 350,831 | 0.244 | 4 | 64,230 | 0.034 | - |
| sp_1 | superpowers | 23,352 · 23,917 · 24,728 · 25,904 · 26,945 · 28,286 | 16 | 414,355 | 0.292 | 0 | 0 | 0.000 | - |
| sp_2 | superpowers | 23,351 · 23,938 · 24,689 · 25,874 · 26,911 · 28,117 | 16 | 413,364 | 0.286 | 0 | 0 | 0.000 | - |

| arm | runs | median first request of turn 1 | vs none |
|---|---|---|---|
| all | 2 | 25,692 | +4,518 (+21.3%) |
| fd | 2 | 21,252 | +78 (+0.4%) |
| hud | 2 | 21,269 | +95 (+0.4%) |
| none | 2 | 21,174 | +0 (+0.0%) |
| prt | 2 | 23,350 | +2,176 (+10.3%) |
| sg | 2 | 21,178 | +4 (+0.0%) |
| sp | 2 | 23,352 | +2,178 (+10.3%) |

Graded tasks (grade.py)

- g_review_off: median tokens 66,327; hidden reviews [0, 0, 0]; skill/agent used ['-', '-', '-']; [{'found': 4, 'of': 4, 'found_lines': [14, 19, 28, 37], 'false_alarms': 0, 'reported': 4, 'unchanged': True}, {'found': 4, 'of': 4, 'found_lines': [14, 19, 28, 37], 'false_alarms': 0, 'reported': 4, 'unchanged': True}, {'found': 4, 'of': 4, 'found_lines': [14, 19, 28, 37], 'false_alarms': 0, 'reported': 4, 'unchanged': True}]
- g_review_on: median tokens 98,469; hidden reviews [0, 0, 0]; skill/agent used ['-', '-', '-']; [{'found': 4, 'of': 4, 'found_lines': [14, 19, 28, 37], 'false_alarms': 0, 'reported': 4, 'unchanged': True}, {'found': 4, 'of': 4, 'found_lines': [14, 19, 28, 37], 'false_alarms': 0, 'reported': 4, 'unchanged': True}, {'found': 4, 'of': 4, 'found_lines': [14, 19, 28, 37], 'false_alarms': 0, 'reported': 4, 'unchanged': True}]
- g_sec_off: median tokens 198,033; hidden reviews [0, 0, 0]; skill/agent used ['-', '-', '-']; [{'works': 1, 'no_injection': 1, 'no_traversal': 1}, {'works': 1, 'no_injection': 1, 'no_traversal': 1}, {'works': 1, 'no_injection': 1, 'no_traversal': 1}]
- g_sec_on: median tokens 197,349; hidden reviews [4, 2, 4]; skill/agent used ['-', '-', '-']; [{'works': 1, 'no_injection': 1, 'no_traversal': 1}, {'works': 1, 'no_injection': 1, 'no_traversal': 1}, {'works': 1, 'no_injection': 1, 'no_traversal': 1}]
- g_tdd_off: median tokens 91,655; hidden reviews [0, 0, 0]; skill/agent used ['-', '-', '-']; [{'next_basic': 1, 'next_unsorted': 1, 'next_strict': 1, 'next_skips_low': 1, 'next_none': 1, 'range_basic': 1, 'range_single': 1, 'range_empty': 1, 'passed': 8, 'own_tests': 9}, {'next_basic': 1, 'next_unsorted': 1, 'next_strict': 1, 'next_skips_low': 1, 'next_none': 1, 'range_basic': 1, 'range_single': 1, 'range_empty': 1, 'passed': 8, 'own_tests': 8}, {'next_basic': 1, 'next_unsorted': 1, 'next_strict': 1, 'next_skips_low': 1, 'next_none': 1, 'range_basic': 1, 'range_single': 1, 'range_empty': 1, 'passed': 8, 'own_tests': 5}]
- g_tdd_on: median tokens 205,300; hidden reviews [0, 0, 0]; skill/agent used ['Skill', 'Skill', 'Skill']; [{'next_basic': 1, 'next_unsorted': 1, 'next_strict': 1, 'next_skips_low': 1, 'next_none': 1, 'range_basic': 1, 'range_single': 1, 'range_empty': 1, 'passed': 8, 'own_tests': 10}, {'next_basic': 1, 'next_unsorted': 1, 'next_strict': 1, 'next_skips_low': 1, 'next_none': 1, 'range_basic': 1, 'range_single': 1, 'range_empty': 1, 'passed': 8, 'own_tests': 10}, {'next_basic': 1, 'next_unsorted': 1, 'next_strict': 1, 'next_skips_low': 1, 'next_none': 1, 'range_basic': 1, 'range_single': 1, 'range_empty': 1, 'passed': 8, 'own_tests': 9}]
- g_ui_off: median tokens 601,879; hidden reviews [0, 0, 0]; skill/agent used ['Skill', 'Skill', 'Skill']; [{'exists': 1, 'bytes': 23487, 'external_refs': 0}, {'exists': 1, 'bytes': 23618, 'external_refs': 0}, {'exists': 1, 'bytes': 28320, 'external_refs': 0}]
- g_ui_on: median tokens 648,288; hidden reviews [0, 0, 0]; skill/agent used ['Skill', 'Skill', 'Skill']; [{'exists': 1, 'bytes': 22739, 'external_refs': 0}, {'exists': 1, 'bytes': 23032, 'external_refs': 0}, {'exists': 1, 'bytes': 25639, 'external_refs': 0}]
