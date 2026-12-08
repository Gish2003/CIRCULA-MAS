# Assumptions and sources

"Synthetic" means chosen for the simulation, not measured. Values are in
`circula/config.py`.

**Check every source in its original form before citing it.** The notes below come
from search-result summaries and abstracts, not from reading the full documents.

## Context sources

| Topic | Source | What it is reported to say |
|---|---|---|
| Composting stations, Western Province | Manipura et al., *Waste Management Bulletin*, 2025 ([record](https://agris.fao.org/search/es/records/685287f3aab9439e79fd55c9)) | 22 stations; process time 2.5-4.5 months; 1-15% of collected organic waste converted to compost |
| Source segregation | IGES working paper ([PDF](https://www.iges.or.jp/en/publication_documents/pub/workingpaper/en/11230/SOURCE-SEGREGATED+WASTE+COLLECTION+IN+SRI+LANKA_web_20210317.pdf)) | challenges of source-segregated collection |
| Centralized composting | IGES working paper ([PDF](https://www.iges.or.jp/en/publication_documents/pub/workingpaper/en/11087/Towards+Sustainable+Operation+and+Management+of+Centralized+Composting+in+Sri+Lanka_Web.pdf)) | operation and management issues |
| Organic share of municipal waste | UNESCAP Matale document ([PDF](https://www.unescap.org/sites/default/d8files/5.%20Matale%20.pdf)) | about 71% organic in Matale |

## Parameters

| Parameter | Value | Basis |
|---|---|---|
| Maturity time | 90 and 120 days | inside the reported 2.5-4.5 months |
| Compost yield | 40% of clean feedstock | **synthetic, and much higher than the 1-15% reported above** |
| Household organic waste | 1.5 kg/day | synthetic; consistent with roughly 0.4-0.6 kg per person per day of mostly organic waste |
| Restaurant / market waste | 18 / 90 kg/day | synthetic |
| Segregation quality | mean 0.75 +/- 0.20 | synthetic |
| Contamination range | 2-35% | synthetic |
| Facility capacities | see model_spec.md | synthetic |
| Vehicle capacity, distance | 300 kg, 60 km/day | synthetic |
| Prices and costs (LKR) | price 20/kg, transport 100/km, processing 4-8/kg | synthetic |
| Demand | 130 kg/day, two seasonal peaks | synthetic |

## The yield assumption matters

A 40% yield describes well-run composting. The stations in the Western Province study
reportedly convert far less. With a 15% yield the simulated supply would fall well
below demand, which changes the compost-market results (demand met, unsold stock).
Treat those results as conditional on this value, or run a sensitivity test on
`COMPOST_YIELD`.
