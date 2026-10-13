taf-compleasm 0.2.10-r1

Purpose:
  Assess genome/protein completeness with explicitly selected BUSCO lineages.

Usage:
  taf-compleasm -- --help
  taf-compleasm -- --version
  taf-compleasm compleasm SUBCOMMAND [ARGS...]
  taf-compleasm COMMAND [ARGS...]

Prepare a database:
  Choose an exact lineage (no default all); ODB12 is upstream's default.
  mkdir -p "$HOME/.local/share/taffish/databases/compleasm"
  cd "$HOME/.local/share/taffish/databases/compleasm"
  taf-compleasm compleasm-db --lineage eukaryota_odb12.2 \
    --db-root "$PWD/c2615b6e" --dry-run
  Repeat without --dry-run to download. Use the same backend as below.
  To add a different selection, choose a NEW directory; never overwrite a root.
  For autolineage, also select --placement odb12.2 and needed descendant lineages.

Common tasks:
  taf-compleasm compleasm run -a genome.fa -o out -l eukaryota \
    --odb odb12.2 -L /compleasm-db -t 8
  taf-compleasm compleasm protein -p proteins.faa -o protein-out \
    -l eukaryota --odb odb12.2 -L /compleasm-db -t 8
  taf-compleasm compleasm miniprot -a genome.fa -p proteins.faa -o align -t 8
  taf-compleasm compleasm list --local --odb odb12.2 -L /compleasm-db

Database selection:
  export TAFFISH_COMPLEASM_DB_PATH=/absolute/prepared/library
  Otherwise personal, /usr/local/share and /opt/taffish database locations
  ending in databases/compleasm/c2615b6e are searched in that order.
  Prepared libraries mount read-only at /compleasm-db.
  Set TAFFISH_COMPLEASM_DB_AUTO_MOUNT=0 to disable discovery.
  Use -L for an explicit visible path. Missing/corrupt resources fail offline.

Backend-specific use:
  Run with the database selection above:
  Docker:    TAFFISH_CONTAINER_BACKEND=docker taf-compleasm compleasm run \
               -a genome.fa -o out-d -l eukaryota --odb odb12.2 -L /compleasm-db
  Podman:    TAFFISH_CONTAINER_BACKEND=podman taf-compleasm compleasm run \
               -a genome.fa -o out-p -l eukaryota --odb odb12.2 -L /compleasm-db
  Apptainer: TAFFISH_CONTAINER_BACKEND=apptainer taf-compleasm compleasm run \
               -a genome.fa -o out-a -l eukaryota --odb odb12.2 -L /compleasm-db
  Database installation uses the current directory (host-writable) on all three:
    TAFFISH_CONTAINER_BACKEND=docker taf-compleasm compleasm-db --lineage \
      eukaryota_odb12.2 --db-root "$PWD/c2615b6e"
    TAFFISH_CONTAINER_BACKEND=podman taf-compleasm compleasm-db --lineage \
      eukaryota_odb12.2 --db-root "$PWD/c2615b6e"
    TAFFISH_CONTAINER_BACKEND=apptainer taf-compleasm compleasm-db --lineage \
      eukaryota_odb12.2 --db-root "$PWD/c2615b6e"
  Admins may install once in a site directory; users only need read access.
  For manual binds or site permissions, see the README.

Inputs and options:
  -a genome FASTA / -p protein FASTA; -o output; -t threads.
  -l lineage and --odb must match the installed member.
  --min_complete is deprecated and ignored by upstream.
  Keep library/input/output paths free of spaces (upstream subprocess limitation).

Key outputs:
  summary.txt; full_table.tsv; assembly mode also emits GFF and BUSCO-style table.
  Use a fresh output directory; existing completion markers can skip work.

Immediate notes:
  Analysis uses verified local libraries and never downloads missing members.
  compleasm-upstream is the unmodified CLI for manual libraries/online fallback;
  it may download data and write -L. Do not point it at a shared read-only root.
  Explicit compleasm download / list --remote also use upstream online behavior.
  Use an explicit persistent -L directory for these online commands.
  Native images: linux/amd64 and linux/arm64. Apptainer requires Linux.

More help:
  taf-compleasm compleasm-db --help
  taf-compleasm compleasm run --help
  https://github.com/taffish/compleasm

Wrapper options:
  taf-compleasm --help       Show this TAFFISH help.
  taf-compleasm --version    Show wrapper version.
  taf-compleasm --compile    Print generated shell.
  taf-compleasm -- --help    Show upstream help.
