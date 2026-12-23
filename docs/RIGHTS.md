# Source, rights and distribution register

**WellBot : Global Wellness Assistant Chatbot**  
V2.0 · Privacy-Focused Multilingual Wellness Assistant

**Scope.** This is an evidence inventory for a proposed distribution. It does not settle ownership or establish clinical quality. This directory contains application source and synthetic examples. The separate static build also contains original HTML, JavaScript, artwork and local fonts. Neither distribution contains pretrained models, the original database or private question sets.

## Application and attribution

The supplied [license](../LICENSE) names Omkar Bondge, 2025, and matches the [MIT terms](https://opensource.org/license/mit). Preserve the copyright and permission notice. The original team report identifies the four participants listed in the README. The confirmed mentor credit is Dr. K. Santhiya. This edition uses the project owner’s confirmed team and mentor spellings. Historic materials vary in how they list the mentor. Confirm authority to publish the team work and the individual additions, permission to use internship names descriptively, and permission for screenshots. No branding or endorsement rights are claimed.

Project source includes the React interface, hand-coded landscape and leaf mark, Flask application, custom Rasa actions, domain, dialogue rules, configuration, intent-only stories, test assertions, fixtures and technical diagrams. This source edition omits starter artwork, unused icon sprite, original utterance files and bundled vendor directories. Third-party libraries remain separately licensed. The screenshot set contains synthetic UI states and illustrations, with no observed personal identifiers. It remains subject to owner sign-off.

## Data and model decisions

| Material | Source evidence | Proposed treatment and authorized access |
|---|---|---|
| Observation CSV and archived tables | Original internship repository, 50,000 observation rows. No verifiable originating dataset license, consent chain or public distribution grant found. | Excluded, including copies in prior paths. Ask the owner for the data source, consent and usage conditions before requesting access. Unnecessary for the demo or live chat. |
| Bilingual knowledge CSV and revisions | Original project catalog, 91 unreviewed records. General references in project documents do not provide row-level provenance. | Excluded. Require text and translation rights, provenance and a separate qualified review. An authorized maintainer obtains the matching catalog privately. |
| English, Hindi and mixed NLU examples, canonical alias lists, baseline copies | Legacy Rasa data plus later project revisions and lexical additions. The combined lineage has no standalone redistribution grant on file. | Excluded. Request the matching private revision from the maintainer. Public rules, stories and domain contain control logic. Fresh fixture examples are separate. |
| Frozen dev, test, challenge and mixed sets, expected labels, evaluation predictions and reports with prompts | Local earlier-phase synthetic evaluation artifacts. Some reference excluded catalog keys or training data. | Excluded except independently stated aggregate metrics and reviewed screenshots. Ask the owner for the frozen manifest and original predictions for authorized reproduction. |
| Recorded demonstration and tests | Synthetic prompts, selected V3 prediction metadata, illustrative workflow labels and small newly authored English and Hindi NLU examples, an eight-row non-advisory test catalog and test-only term mapping. | Included as synthetic fixtures, with no historical score attributed to them. Do not use them to train or replace the private catalog. |
| Optional semantic encoder and local vector index | Project-specific projection fitted from local training examples by the earlier concept setup code. The learned file contains training-derived material. The index is derived from the private catalog. | Excluded. No pretrained embedding model or external model download is required. Request the original matching inputs from the owner if this disabled feature is separately authorized. |

### Archive inventory

Every archive below is excluded. The original project's history establishes possession of the first five files. It does not establish training-data rights. The two additional timestamped files are local runs of unverified lineage. The last two appear in the private model evaluation record. The framework license cannot separately establish a right to distribute learned content.

| Archive | Evidence |
|---|---|
| `20251117-155344-rigid-title.tar.gz` | Original tracked Rasa artifact |
| `20251117-155403-equilateral-wash.tar.gz` | Original tracked Rasa artifact |
| `20251117-160958-maroon-triplet.tar.gz` | Original tracked Rasa artifact |
| `20251117-162448-animato-repo.tar.gz` | Original tracked Rasa artifact |
| `20251117-163348-watery-stool.tar.gz` | Original tracked Rasa artifact |
| `20260723-200043-purple-gram.tar.gz` | Local earlier build |
| `20261209-170104-ash-neutron.tar.gz` | Local earlier build |
| `wellbot-v2.tar.gz` | Historical local comparison |
| `wellbot-v3.tar.gz` | Historical local V3 and required private runtime input |

**Authorized access.** Ask the original maintainer for written permission covering the intended use, a matching private source snapshot, trusted checksums and the exact signed-off model. Keep it outside the publication repository. The private app expects `backend/rasa_bot/models/wellbot-v3.tar.gz`, `backend/rasa_bot/actions/aliases.json` and `backend/web_api/health_knowledge.csv`. The private web build also uses `docs/PHASE3.md` and `summary.json`, `A-test.json` and `B-test.json` under `evaluation/phase3/results/`. Verify V3 against an independently trusted manifest and the loader’s pinned digest before loading. No public download location is established. The release preference after clearance is a controlled versioned artifact with verification information. Git LFS would still distribute the binary.

## Third-party components

The standalone files contain the project MIT notice and unmodified Inter Latin, Fraunces Latin and Noto Sans Devanagari Devanagari WOFF2 subsets. Each Fontsource package's SIL OFL notice is included in [NOTICES.txt](../frontend/public/tour/NOTICES.txt). Keep all notices with every copy. The static tour contains no compiled React bundle. The illustration uses authored SVG geometry and the existing project mark.

The full source references React, Lucide, Chart.js, other libraries and build tools by package name. Their binaries and container layers are excluded. Check the lockfile and all applicable third-party terms before bundling. Metadata in the replay was generated from synthetic prompts with local V3. Confirm permission for this output, team source and screenshots before publication. This inventory does not grant rights or establish permission.
