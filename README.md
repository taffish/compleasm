# Compleasm

Compleasm assesses the completeness of genome assemblies and protein sets using BUSCO marker genes.

Compleasm is developed by the [Compleasm project](https://github.com/huangnengCSU/compleasm). [TAFFISH](https://taffish.com) maintains this package and its container images.

> If you find TAFFISH useful in your research, please [cite our paper](https://doi.org/10.1093/bioinformatics/btag825).

**TAFFISH Tool** · `compleasm` · `0.2.10-r1`

📖 **Documentation** — Find installation instructions and package help on [TAFFISH Hub](https://taffish.github.io/en/apps/compleasm/0.2.10-r1/).\
📦 **Container images** — Available on [Docker Hub](https://hub.docker.com/r/taffish/compleasm) and [GHCR](https://github.com/taffish/compleasm/pkgs/container/compleasm).

**[Installation](#installation) · [Data and Databases](#data-and-databases) · [Quick Start](#quick-start) · [Usage](#usage) · [Inputs and Outputs](#inputs-and-outputs) · [Technical Details](#technical-details) · [Citation](#license-and-citation)**

## What's Included

Compleasm 0.2.10 checks genome and protein completeness. Name the desired command after the launcher.

- **Analysis** — The default `compleasm` uses verified local libraries for analysis. `compleasm-upstream` exposes the original CLI with online fallback.
- **Libraries** — `compleasm-db` downloads and verifies selected BUSCO resources. Lineage data are separate. Explicit `compleasm download` and `compleasm list --remote` also use the network.

## Installation

New to TAFFISH? [Install TAFFISH](https://github.com/taffish/taffish-docs/blob/main/en/quick-start.en.md#install-taffish) and prepare a supported container backend first.

Container platforms: `linux/amd64`, `linux/arm64`.

```sh
taf update
taf install compleasm 0.2.10-r1
```

## Data and Databases

<details>
<summary>Resources, Databases, and Platform</summary>

Each dated lineage archive and each dated placement-file archive is an independent
resource unit. This app pins the official 2026-10-08 catalog (1,248 rows):
SHA256 `c2615b6ec8b7a65d70ab5c995180e16d5d8b9898b8ff69e620cddb8e9e7f91f5`,
upstream MD5 `dadbe48e909083f816eab8efb874bc34`. Catalog version is independent
of the app version. ODB10/12/12.2 are supported; ODB12 is upstream's default.

Personal setup, from the persistent host parent directory:

```sh
mkdir -p "$HOME/.local/share/taffish/databases/compleasm"
cd "$HOME/.local/share/taffish/databases/compleasm"
taf-compleasm compleasm-db --lineage eukaryota_odb12.2 \
  --db-root "$PWD/c2615b6e" --dry-run
# Inspect exact IDs, dates, URLs, MD5s and license, then repeat without --dry-run.
```

Repeat `--lineage` to select multiple members. `--placement odb12.2` selects the
corresponding eukaryota placement files and requires explicit
`--lineage eukaryota_odb12.2`. It does not select descendant lineages on your behalf.
The complete chosen root is immutable: different selections use a NEW root and
`TAFFISH_COMPLEASM_DB_PATH`. There is deliberately no destructive `--force`.
`--verify --db-root PATH` checks every installed file, not just a completion marker.

The installer uses one download at a time, bounded curl retries, resumable private
cache files, official MD5 validation, computed archive/file SHA256 inventory,
a directory lock and same-filesystem staging/atomic promotion. Partial installations
are not exposed as ready roots; corrupt cache fails closed. Existing complete roots
are reverified before an idempotent skip. All archive entries are validated; no
symlinks/devices/path traversal are extracted. Full dataset bytes are retained.
Successful caches are retained for explicit reuse; after confirming no active
installer, an administrator may remove only the documented `.<root-name>.cache`.
Do not delete an active lock or staging directory.

Catalogs do not publish byte sizes; dry-run explicitly reports unknown. The
installer checks a default 1 GiB free-space reserve before each download and the
actual uncompressed archive size before extraction. This reserve is not a database
size estimate: allocate ample space for archive + extracted data and cache.
`--source-dir` can import exact official archives obtained separately; identity
checks are unchanged. Online catalog refresh is not automatic.

#### Administrator-once / system-wide sharing

An administrator can create a writable parent and run the same installer there:

- `/usr/local/share/taffish/databases/compleasm/c2615b6e`
- `/opt/taffish/databases/compleasm/c2615b6e`

The installer does not sudo, chown, install host software or change unrelated paths.
Use the site's normal authorized administration mechanism. Installed directories
are 0755 and data files 0644, owned by the installer. Ordinary users need traverse/read
permissions only; wrapper mounts are read-only even for the owner. No user needs to
redownload or modify a prepared root.

The installation parent must be a physical directory that is not group/world
writable. Create a dedicated parent with suitable permissions (for example, use
`umask 022` before creating it); do not change unrelated shared directory permissions.

Discovery priority is explicit `TAFFISH_COMPLEASM_DB_PATH`, personal path above,
then /usr/local/share, then /opt/taffish. Host discovery resolves symlinks and
checks manifest/READY binding; analysis validates the full inventory in the container.
The first found root never falls through to another because a member is missing.
An invalid explicit path fails closed. Set `TAFFISH_COMPLEASM_DB_AUTO_MOUNT=0`
to disable discovery. The stable mount is `/compleasm-db`; users still pass `-L`
and select lineage/ODB themselves. Auto bind paths containing whitespace, commas,
colons or glob characters are rejected; use a safe physical host path.

</details>

## Quick Start

Use `genome.fa`, a fresh `out/` path and a prepared `eukaryota` lineage for `odb12.2` mounted at `/compleasm-db`. The image does not include the database.

```sh
taf-compleasm-v0.2.10-r1 compleasm run -a genome.fa -o out -l eukaryota  --odb odb12.2 -L /compleasm-db -t 8
```

Read `out/summary.txt` for completeness counts and verify the dataset version in the header.

## Usage

```sh
taf install compleasm 0.2.10-r1
taf-compleasm -- --version
taf-compleasm -- --help
export TAFFISH_COMPLEASM_DB_PATH=/absolute/prepared/library
taf-compleasm compleasm run -a genome.fa -o out -l eukaryota \
  --odb odb12.2 -L /compleasm-db -t 8
taf-compleasm compleasm protein -p proteins.faa -o proteins-out \
  -l eukaryota --odb odb12.2 -L /compleasm-db -t 8
taf-compleasm compleasm miniprot -a genome.fa -p proteins.faa -o align -t 8
```

### Command Mode

Use `taf-compleasm compleasm run ...`, not `taf-compleasm run ...`:
the latter tries to execute a program named run. `taf-compleasm miniprot`
runs the standalone miniprot executable; `taf-compleasm compleasm miniprot`
runs Compleasm's subcommand. Wrapper `--help` differs from upstream `-- --help`.

### Backend Usage and Capability Matrix

Native platforms: linux/amd64 and linux/arm64. Apptainer needs a Linux host.
Select `TAFFISH_CONTAINER_BACKEND=docker`, `podman` or `apptainer`.
All ordinary commands are otherwise identical.

| Capability | Docker | Podman | Apptainer |
| --- | --- | --- | --- |
| Prepared root | automatic read-only volume | same | automatic read-only bind |
| Installer in current directory | wrapper current-directory bind | same | same |
| Manual read-only root | `TAFFISH_DOCKER_RUN_ARGS='--volume=/host/db:/compleasm-db:ro'` | `TAFFISH_PODMAN_RUN_ARGS='--volume=/host/db:/compleasm-db:ro'` | `TAFFISH_APPTAINER_RUN_ARGS='--bind=/host/db:/compleasm-db:ro'` |
| Offline execution policy | `TAFFISH_DOCKER_RUN_ARGS='--network none'` | `TAFFISH_PODMAN_RUN_ARGS='--network none'` | `TAFFISH_APPTAINER_RUN_ARGS='--net --network none'` (site must allow user net namespaces) |

Manual fallback: disable auto mount, replace /host/db with a real prepared directory,
set the matching RUN_ARGS above, then call the same `taf-compleasm compleasm run ... -L /compleasm-db`.
Network policy is optional/site-specific; the default analysis downloader is offline
without relying on engine firewall arguments. Explicit upstream download commands
and the installer require online access unless exact archives are supplied locally.

### TAFFISH help

```sh
taf-compleasm-v0.2.10-r1 --help
```

See [this release on TAFFISH Hub](https://taffish.github.io/en/apps/compleasm/0.2.10-r1/) for the original help and, where available, structured guides, parameters and command previews.

## Inputs and Outputs

### Inputs

| Input | Meaning | Notes |
| --- | --- | --- |
| FASTA genome / proteins | Project-specific analysis inputs | Not shared downloadable resources |
| miniprot GFF | Input for analyze | Upstream format |
| BUSCO lineage / placement | Reusable versioned database members | Explicit lineage/ODB, verified snapshot |

Use absolute or current-directory-visible paths. Upstream assembles subprocess
commands with shell-like splitting: avoid spaces in input/output/library paths.

### Output Notes

`summary.txt` reports S/D/F/I/M (as applicable) and N; assembly analysis writes
lineage-specific tables, GFF, translated proteins and marker genes.
0.2.10 adds version/dataset headers. Existing stage markers may skip work:
choose a fresh output directory. These are completeness estimates, not a substitute
for biological review or a guarantee that an assembly is correct.

## Technical Details

Release: [v0.2.10-r1](https://github.com/taffish/compleasm/tree/v0.2.10-r1) · [Package manifest](https://github.com/taffish/compleasm/blob/3e601fcb692cd290268123e1d905c6c0f7bdf4f4/taffish.toml) · Image: `ghcr.io/taffish/compleasm:0.2.10-r1`

<details>
<summary>Package overview</summary>

`compleasm` packages [Compleasm](https://github.com/huangnengCSU/compleasm) for TAFFISH.

Package identity:

- name: `compleasm`; command: `taf-compleasm`; kind: `tool`
- version: `0.2.10-r1`; image: `ghcr.io/taffish/compleasm:0.2.10-r1`
- upstream: [v0.2.10](https://github.com/huangnengCSU/compleasm/releases/tag/v0.2.10)
- source commit: `a275e9f40ef595e6d2c30dabc0ad75d6490ae923`
- runtime: `compleasm 0.2.10`; TAFFISH packaging license: Apache-2.0

</details>

<details>
<summary>What This App Packages</summary>

Compleasm assesses assembly/protein completeness using BUSCO marker genes.
This successor retains the source-install route and native amd64/arm64 images.
The upstream scientific implementation is unmodified. A narrow Python launcher
replaces only the downloader in analysis commands: a selected, verified library
is read-only, missing members fail closed, and unnecessary implicit downloads
(eukaryota/placement files for a manually selected lineage) are avoided.
The unchanged original console script is also available as `compleasm-upstream`.

Upstream 0.2.10 fixes offline URLError handling and archive extraction, adds
dataset identity headers to summaries/BUSCO-style tables, and explicitly marks
`--min_complete` as deprecated/ignored. Completeness calculations remain upstream's.

</details>

<details>
<summary>Scope</summary>

This app supports all six CLI subcommands: run, analyze, protein, miniprot,
download and list; standard and autolineage executable dependencies are included.
Prepared-library analysis is offline. Explicit `download` / `list --remote`
and `compleasm-upstream` preserve upstream online behavior and require a persistent,
writable `-L` directory. Those mutable downloads are not a managed snapshot.

No production database is bundled. Auto-lineage needs eukaryota, its placement
files and whichever descendant lineage it selects; missing members fail closed,
not downloaded automatically. Preparing the entire catalog is never the default.
The official release README, setup entry points and source expose CLI only:
no official GUI, optional viewer extra, service or report UI was identified.
GUI lifecycle/browser gates therefore do not apply.

</details>

<details>
<summary>Container Contents</summary>

- Compleasm 0.2.10, miniprot 0.18 and HMMER 3.4
- SEPP 4.5.6, PASTA 1.9.3, pplacer 1.1.alpha22, guppy and Java
- Python 3.11, pandas 2.2.3 and DendroPy 5.0.8
- `compleasm-db`: explicit verified library installer/checker
- `compleasm-upstream`: unchanged native CLI; `compleasm`: offline-analysis adapter

Source SHA256:
`047ca8dbfec03505289e4682bd1d40d27f0e0d0e9654f6b71477229dd4c396f7`.
Base multi-platform digest is pinned in Dockerfile. Exact resolved Conda packages,
source provenance, upstream README and software licenses remain under
`/opt/compleasm/share/`. Build checks only version/help/import/tiny non-rendering
paths; full analyses and resource tests run after the image is built.

</details>

<details>
<summary>Boundaries</summary>

Ordinary analysis is unmodified upstream scientific code with a managed offline
downloader; it does not accept an unmanifested library. For manually curated
libraries use the explicit `compleasm-upstream` command and upstream's `-L`
semantics, noting its online fallback and write behavior. Do not use it to mutate
a prepared snapshot. Full autolineage phylogenetic placement on production data
has not been validated. Synthetic tests prove packaging mechanics, not scientific
equivalence across all BUSCO datasets.

</details>

<details>
<summary>Testing</summary>

The repaired 0.2.10-r1 candidate passed the local pre-release checks. Both native images passed final
app-root-context builds with dependency notices retained and verified.
The ARM64 image passed 62 fresh/offline Podman probes (31 normal + 31 read-only),
plus 24 real-wrapper checks with ordinary UID 501,
actual database binds, read-only write denial, persistent assembly/protein output,
pipe, override/disable, symlink, malformed paths and missing/corrupt resources.
On native AMD64 Linux, Docker and Podman each passed the same 62 exact probes,
and a read-only Apptainer SIF made from that same OCI passed all 31. All three
backends passed 24 real-wrapper checks each as ordinary UID 1001. In total:
217 exact probes and 96 wrapper checks. Failure injection also verified that
subprocess stage, exit status and log details remain visible.
Installed helpers/catalog and the unchanged upstream scientific module were
independently SHA256-bound to the source. Host static/resource transaction checks
also passed; they are not substitutes for backend tests.

The final images are 732,171,600 bytes (ARM64) and 721,998,089 bytes (AMD64),
measured by Docker inspect. Package caches,
headers/static libraries and Java source/development archives were removed in
their installation layer; runtime Java, SEPP data/configuration and licenses remain.
ARM64 uses Java8, so version probes use the portable `java -version` form.
The launcher also covers the Conda-priority executable path used during activation.
Both notice inventories cover all 70 installed Conda packages: 190 retained files
on ARM64 and 328 on AMD64, including original texts and provenance. The difference
comes from platform-specific packages such as Java; shared app/helper/supplement
bytes are identical. The 22 notice unit tests, 25 host static checks and 15 resource
transaction checks passed. Missing/corrupt/escaping/mismatched notice inputs fail
closed. The original 12 supplemental texts also match their pinned source archives
byte-for-byte, and Git preserves their original line endings.

ARM64 Docker and ARM64 Apptainer combinations are not separately validated:
the local Docker engine stalled before starting containers, and no native ARM64
Apptainer runner was available. The native-platform and backend evidence axes
are independently closed. The resource mount syntax is architecture-neutral;
its Docker/Podman variants were exercised on AMD64 and its ARM64 Podman path
was exercised separately. No additional architecture/backend coupling was found.
This is not a claim that every combination or the future GitHub Action already
passed. Observe the published Action/Index results; any real failure needs an
immutable successor, not an overwritten release.

Extended tests verified one official microsporidia_odb12.2 archive dated 2026-05-13
(32,386,070 bytes): all three backends installed it offline from the checked archive,
reverified/idempotently reused it, rejected writes through the resource mount and
analyzed one reference protein against all 514 profiles (one complete hit).
Resource files were also readable by a second container UID; that is a permissions
probe, not a second real user's wrapper session. Full-catalog downloads, full
production autolineage and privileged installation in actual host site directories
remain unvalidated. Ordinary smoke downloads no production data.

Runtime write map: installed code and verified library are read-only; analysis
outputs go to explicit -o, disposable tests to unique /tmp, installer state/cache
to its explicit host-bound parent. Python bytecode is disabled. No VOLUME/overlay
assumption or fake mounted marker is used.

</details>

## Troubleshooting

- Missing member: prepare a new selection/root and set DB_PATH; do not remove READY.
- Corrupt inventory: preserve the affected root for diagnosis and reinstall to a new root.
- Concurrent installer: wait for its lock owner; do not remove a live lock.
- Empty summaries: inspect logs and correct input/lineage choice; use a fresh output.
- Incorrect subcommand: name `compleasm` explicitly after `taf-compleasm`.

## License and Citation

TAFFISH packaging: `Apache-2.0`.

Upstream license information: Apache-2.0 AND MIT.

TAFFISH packaging: Apache-2.0. Compleasm: Apache-2.0; its BUSCO-derived
code is MIT (`LICENSE-BUSCO`). Before pruning Conda caches, the build archives
original package/installed notices and per-package provenance under
`/opt/compleasm/share/licenses/conda/`. The inventory records the exact installed
identity, package URL/checksums, and each retained file's size/SHA256; offline
verification checks both the files and the installed package set. Missing or
unrecognized notices stop the build rather than passing on a license-name string.
FreeType split-package notices, GCC runtime exceptions plus full GPL-3 text,
and SQLite's original public-domain header are retained explicitly.
FastTree 2.2.0, MUSCLE 3.8.1551, pplacer 1.1.alpha22 and RAxML 8.2.13 need
supplements from their checksum-verified official sources. Original notices and
source/member hashes are in `docker/license-supplements/`; their installed version
and Conda recipe source identity must match. This includes pplacer's MCL component
and RAxML's sse2neon attribution. MUSCLE's original 3.8.1551 source credits donate
it to the public domain, whereas this Conda package declares GPL-3.0-only: both
the original notice and package metadata are retained without silently rewriting
either or substituting a newer MUSCLE license. No scientific source is patched.
BUSCO datasets are [CC-BY-ND-4.0](https://busco.ezlab.org/#license), separate from
software licenses. Preserve attribution; this installer neither edits scientific
data nor republishes a modified database. Cite ODB12/12.2:
[OrthoDB and BUSCO update](https://doi.org/10.1093/nar/gkae987); ODB10:
[BUSCO update](https://doi.org/10.1093/molbev/msab199).
Cite Compleasm: Huang and Li (2023), DOI
[10.1093/bioinformatics/btad595](https://doi.org/10.1093/bioinformatics/btad595).

### Citing TAFFISH

Han K et al. [TAFFISH: shell-native command-level reproducibility for bioinformatics](https://doi.org/10.1093/bioinformatics/btag825). *Bioinformatics*. 2026;42(12):btag825.
