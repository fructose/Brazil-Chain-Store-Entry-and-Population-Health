# Three-state audit, step 5 of 5: the dashboard's extra files.
#   python scripts/three_state_audit/dashboard_extras.py results/<run folder>
# 1. Adds the row keys the dashboard tables need to the activity-profile files written by cnae.py.
# 2. Builds cnae_minimarket_by_chain.csv from tables/minimarket_profile_by_treat.csv.
# 3. Writes audit.json: the audit findings table. Its text was written by the analyst on 16 Dec 2026 from the
#    checks in load.py / analysis.py / cnae.py and the numbers they print; it is kept here so the file can be
#    regenerated exactly. Change the text here, never in the output file.
import json, sys
import pandas as pd

if len(sys.argv) < 2:
    sys.exit("usage: python scripts/three_state_audit/dashboard_extras.py results/<run folder>")
RUN = sys.argv[1].rstrip("/")
D = f"{RUN}/dashboard_data"

er = pd.read_csv(f"{D}/cnae_exit_rates.csv")
if "key" not in er:
    er.insert(0, "key", er.format + " | " + er.profile)
    er.to_csv(f"{D}/cnae_exit_rates.csv", index=False)
t = pd.read_csv(f"{D}/cnae_top_secondary.csv", dtype={"cnae": str})
if "key" not in t:
    t.insert(0, "key", t.format + " | " + t.cnae)
    t.to_csv(f"{D}/cnae_top_secondary.csv", index=False)

c = pd.read_csv(f"{RUN}/tables/minimarket_profile_by_treat.csv", index_col=[0, 1])
rows = []
for g in ["No chain store", "First chain entry 2024–26", "Chain store already in 2023"]:
    a = c.loc[(g, 2023)]; b = c.loc[(g, 2026)]
    for p in ["Fresh, no UPF-leaning", "Both fresh and UPF-leaning", "UPF-leaning, no fresh", "Other secondary codes only", "No secondary codes"]:
        rows.append({"key": g + " | " + p, "chain_status": g, "profile": p, "n2023": int(a[p]), "n2026": int(b[p]),
                     "chg_pct": round((b[p] / a[p] - 1) * 100, 1), "share2023_pct": round(a[p] / a.sum() * 100, 1),
                     "share2026_pct": round(b[p] / b.sum() * 100, 1)})
pd.DataFrame(rows).to_csv(f"{D}/cnae_minimarket_by_chain.csv", index=False)

AUDIT = {'rows': [{'id': 1,
           'severity': 'High',
           'issue': 'Only establishments active in a September 2023–2026 snapshot are in the extract',
           'evidence': 'Every row is an active store in one of four snapshots; stores closed before Sept 2023 are '
                       'absent',
           'implication': 'The 2014–2025 panel in the proposal cannot be rebuilt from this file without survivorship '
                          'bias',
           'next_step': 'Pull the full Estabelecimentos files, including deregistered (baixada) records with closure '
                        'dates'},
          {'id': 2,
           'severity': 'High',
           'issue': 'Exits come in administrative waves',
           'evidence': 'Transitions to inapta: 33,216 (2023→24), 2 (2024→25), 17,980 (2025→26); effective dates '
                       'cluster in Nov 2023, Aug 2024 and May–Jul 2026; about 9.5% of the 2023→24 inapta CNPJs are '
                       'active again by 2026',
           'implication': "Yearly exit counts follow Receita Federal's purge calendar, not store closures; the 2024 "
                          'dip in stocks is mostly this',
           'next_step': 'Use baixada as the main exit; report inapta separately; year fixed effects; test robustness '
                        'to excluding purge months'},
          {'id': 3,
           'severity': 'High',
           'issue': 'Store transfers between legal entities show up as exit plus entry',
           'evidence': 'Root 93209765 went from 15 to 102 hypermarkets in 2024; 81% of its new branches are in '
                       "municipalities where another root's hypermarket left; root 47508411 fell from 102 to 49 "
                       'hypermarkets',
           'implication': 'Fake chain entries and fake incumbent exits around ownership changes',
           'next_step': 'Match establishments by address (needs the full file) before defining treatment'},
          {'id': 4,
           'severity': 'Medium',
           'issue': "Many 'new' establishments are old CNPJs reappearing",
           'evidence': 'Of the establishments new to each snapshot, 7,671 (2024), 9,966 (2025) and 8,013 (2026) '
                       'started more than a year earlier; 2,178 CNPJs are missing only in 2024, and 2,111 of those had '
                       'been declared inapta',
           'implication': 'Entries mix openings with reactivations, switches into the five formats, and moves from '
                          'other states',
           'next_step': 'Split entries into openings (activity start within 12 months) and reappearances, as the '
                        'dashboard does'},
          {'id': 5,
           'severity': 'Medium',
           'issue': 'No firm name, size (MEI or porte), address or Simples flag',
           'evidence': 'The extract has 17 columns, all from the Estabelecimentos file',
           'implication': "Can't name chains, separate microentrepreneurs, geocode stores or match addresses",
           'next_step': 'Join the Empresas, Simples and full Estabelecimentos files by CNPJ root'},
          {'id': 13,
           'severity': 'Medium',
           'issue': 'Activity codes describe licences, not shelves',
           'evidence': 'Only 8.7% of the 137,807 CNPJs present in both 2023 and 2026 changed their secondary codes; '
                       '34% of minimarkets and 54% of produce retailers list no secondary code in 2026; only 47% of '
                       'supermarkets list a butcher code',
           'implication': 'A missing code is not a missing product. Codes measure the registered profile: usable for '
                          'shifts in the composition of the network, weak for what any one store sells',
           'next_step': 'Validate a sample against Google Maps or OpenStreetMap categories and store photos; follow '
                        'the CAISAN 2018 food-desert classification for the main outcome'},
          {'id': 6,
           'severity': 'Medium',
           'issue': 'Chain status is judged from three states only',
           'evidence': '133 roots run 10+ super/hypermarkets in SP, MG and RJ in 2026',
           'implication': 'National chains with fewer than 10 stores in these states are treated as independents',
           'next_step': 'Count stores per root nationally'},
          {'id': 7,
           'severity': 'Medium',
           'issue': 'Baixada Santista surge',
           'evidence': 'Cubatão went from 184 to 437 stores (+137%), São Vicente from 748 to 1,102 (+47%), Santos from '
                       '835 to 1,052 (+26%); most new stores opened in 2024 and 70–81% list no secondary activity',
           'implication': 'Looks like a registration wave (e.g. MEI formalization), not new shops',
           'next_step': 'Check MEI status and local programmes before using these municipalities as outcomes'},
          {'id': 8,
           'severity': 'Low',
           'issue': "Meaning of the 'Counted dated deregistration?' flag is unclear",
           'evidence': '42,342 baixadas flagged Yes; 3,841 baixadas dated inside the window flagged No; 305 '
                       'deregistration dates fall before the snapshot (backdated)',
           'implication': 'Exit counts depend on an undocumented rule',
           'next_step': 'Ask the author of the extract for the rule, or recompute from dates'},
          {'id': 9,
           'severity': 'Low',
           'issue': 'Snapshot date is a label',
           'evidence': "'Snapshot month' is 1 September, but 3,473 rows have activity starts between 2 and 14 "
                       'September of the same year',
           'implication': 'The real release date is mid-September; minor for annual timing',
           'next_step': 'Record the actual release date of each file'},
          {'id': 10,
           'severity': 'Low',
           'issue': 'Records whose CNAE changes but that stay active',
           'evidence': "About 5,300–5,600 'active next September' stores per year leave the panel; 97–99% changed "
                       'their primary activity outside the five formats; 55–71 per year are unexplained (likely moved '
                       'state)',
           'implication': 'Format switching is a real exit channel for food retail and should be kept',
           'next_step': 'Track the next primary CNAE nationally'},
          {'id': 11,
           'severity': 'Low',
           'issue': "Workbook references sheets that aren't in the file",
           'evidence': "The guide refers to 'CNPJ charts', '2021 charts', state sheets, 'Store dynamics' and 'Retail "
                       "growth'; the 2021 presentation link points to a private ChatGPT library",
           'implication': "The 2021 benchmark can't be replicated from this file",
           'next_step': 'Share the missing sheets and the 2021 deck'},
          {'id': 12,
           'severity': 'OK',
           'issue': 'Identifiers are clean',
           'evidence': 'All 334,765 CNPJs pass the check-digit test; no duplicate CNPJ × snapshot; IBGE and Receita '
                       'municipality codes map one to one; all 1,590 municipalities present (MG 853, RJ 92, SP 645)',
           'implication': 'Safe to key the panel on CNPJ and IBGE code',
           'next_step': '—'}],
 'meta': [{'label': 'Method',
           'value': 'Checks run in Python on the Retail establishments sheet of CNPJ_Analysis.xlsx (893,491 rows)'}]}

json.dump(AUDIT, open(f"{D}/audit.json", "w"), ensure_ascii=False)
print("dashboard extras written to", D)
