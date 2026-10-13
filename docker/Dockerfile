FROM mambaorg/micromamba:1.5.10-bookworm-slim@sha256:e3797091302382ea841498bc93a7b0a50f7c1448333d5e946d2d1608d0c5f43d
# 构建来源维护：digest 固定基础镜像身份，不保证远端长期保留；拉取失败先核对仓库与平台，勿去掉 digest。
# 以下排错说明不提供材料备份；采用新材料须在候选中重验，已发布身份只能通过后继 release 修复。

ARG COMPLEASM_VERSION=0.2.10
ARG COMPLEASM_COMMIT=a275e9f40ef595e6d2c30dabc0ad75d6490ae923
ARG COMPLEASM_SOURCE_SHA256=047ca8dbfec03505289e4682bd1d40d27f0e0d0e9654f6b71477229dd4c396f7
ARG PYTHON_VERSION=3.11
ARG MINIPROT_VERSION=0.18
ARG HMMER_VERSION=3.4
ARG SEPP_VERSION=4.5.6
ARG DENDROPY_VERSION=5.0.8
ARG PANDAS_VERSION=2.2.3
ARG PASTA_VERSION=1.9.3
ARG PPLACER_VERSION=1.1.alpha22
ARG FASTTREE_VERSION=2.2.0
ARG MUSCLE_VERSION=3.8.1551
ARG RAXML_VERSION=8.2.13
ARG TARGETARCH

USER root

# APT 使用活动 Debian 仓库；基础镜像 digest 不锁定这里的包版本，重试也不能恢复已下架的包。
# 失败先区分网络/索引问题与缺包；恢复旧闭包需可信同版本包或经核验的快照，不能静默换源/升级。
RUN set -eux; \
    for attempt in 1 2 3 4 5 6; do \
      if apt-get -o Acquire::Retries=3 update \
       && apt-get -o Acquire::Retries=3 install -y --no-install-recommends \
            bash \
            ca-certificates \
            curl \
            gzip \
            tar; then \
        break; \
      fi; \
      if [ "$attempt" = "6" ]; then exit 1; fi; \
      apt-get clean; \
      rm -rf /var/lib/apt/lists/*; \
      sleep 5; \
    done; \
    rm -rf /var/lib/apt/lists/*; \
    mkdir -p /tmp/build /opt/compleasm/share/doc/compleasm /opt/compleasm/share/licenses/compleasm; \
    chown -R mambauser:mambauser /tmp/build /opt/compleasm

USER mambauser
WORKDIR /tmp/build

ENV PYTHONDONTWRITEBYTECODE=1

COPY docker/conda-licenses.py /opt/compleasm/lib/conda-licenses.py
COPY docker/license-supplements/ /opt/compleasm/lib/license-supplements/

# 源码按 COMPLEASM_COMMIT + SHA256 校验；404 或校验失败先查官方 commit、文件类型和下载完整性。
# 旧材料仅接受匹配原 SHA256 的可信副本；不能通过盲目重算哈希或跳过校验接纳新内容。
# 下方 Mamba 仍会动态求解：Python 只限定 3.11，pip/setuptools/wheel、包 build 与传递依赖未完整锁定。
# conda-packages.json 是本次安装后的清单，不是可直接重放的输入 lock；另一架构的清单也不能混用。
# 若求解、功能或 conda-licenses.py 失败，核对实际包版本/build/来源及原始 notice，不绕过许可门。
# 需更新依赖时重新确认逐平台闭包、许可、构建自检及离线三后端/wrapper 验证，不只检查主版本号。
RUN set -eux; \
    curl --retry 5 --retry-delay 2 --retry-all-errors -fsSL \
      "https://codeload.github.com/huangnengCSU/compleasm/tar.gz/${COMPLEASM_COMMIT}" \
      -o compleasm.tar.gz; \
    echo "${COMPLEASM_SOURCE_SHA256}  compleasm.tar.gz" | sha256sum -c -; \
    mkdir -p compleasm-src; \
    tar -xzf compleasm.tar.gz --strip-components=1 -C compleasm-src; \
    grep -Fx "__version__ = \"${COMPLEASM_VERSION}\"" compleasm-src/_version.py >/dev/null; \
    micromamba install -y -n base \
      -c conda-forge \
      -c bioconda \
      "python=${PYTHON_VERSION}" \
      pip \
      setuptools \
      wheel \
      "miniprot=${MINIPROT_VERSION}" \
      "hmmer=${HMMER_VERSION}" \
      "sepp=${SEPP_VERSION}" \
      "dendropy=${DENDROPY_VERSION}" \
      "pandas=${PANDAS_VERSION}" \
      "pasta=${PASTA_VERSION}" \
      "pplacer=${PPLACER_VERSION}" \
      "fasttree=${FASTTREE_VERSION}" \
      "muscle=${MUSCLE_VERSION}" \
      "raxml=${RAXML_VERSION}"; \
    /opt/conda/bin/python -m pip install \
      --no-cache-dir \
      --no-deps \
      --no-build-isolation \
      ./compleasm-src; \
    cp compleasm-src/README.md /opt/compleasm/share/doc/compleasm/README.upstream.md; \
    cp compleasm-src/LICENSE /opt/compleasm/share/licenses/compleasm/LICENSE; \
    cp compleasm-src/LICENSE-BUSCO /opt/compleasm/share/licenses/compleasm/LICENSE-BUSCO; \
    micromamba list -n base --json > /opt/compleasm/share/doc/compleasm/conda-packages.json; \
    /opt/conda/bin/python /opt/compleasm/lib/conda-licenses.py collect; \
    sha256sum /opt/compleasm/share/licenses/conda/inventory.json > /opt/compleasm/share/doc/compleasm/conda-notices.sha256; \
    rm -rf /tmp/build/*; \
    micromamba clean --all --yes; \
    rm -rf /opt/conda/include /opt/conda/pkgs/* \
           /opt/conda/jmods /opt/conda/src.zip /opt/conda/lib/src.zip /opt/conda/lib/ct.sym; \
    find /opt/conda -type d -name __pycache__ -prune -exec rm -rf '{}' +; \
    find /opt/conda -type f \( -name '*.a' -o -name '*.pyc' -o -name '*.pyo' \) -delete; \
    /opt/conda/bin/python /opt/compleasm/lib/conda-licenses.py verify

ENV PATH=/opt/compleasm/bin:/opt/conda/bin:${PATH}
ENV PYTHONNOUSERSITE=1
ENV PYTHONPATH=/opt/compleasm/lib

USER root
COPY docker/compleasm_db.py docker/compleasm_offline.py /opt/compleasm/lib/
COPY docker/file_versions.tsv /opt/compleasm/share/file_versions.tsv
COPY docker/compleasm_smoke.py /opt/compleasm/lib/compleasm_smoke.py
COPY docker/test-conda-licenses.py /opt/compleasm/lib/test-conda-licenses.py
RUN mkdir -p /opt/compleasm/bin /compleasm-db /db-install; \
    mv /opt/conda/bin/compleasm /opt/compleasm/bin/compleasm-upstream; \
    ln -s /opt/compleasm/lib/compleasm_offline.py /opt/conda/bin/compleasm; \
    ln -s /opt/compleasm/lib/compleasm_offline.py /opt/compleasm/bin/compleasm; \
    ln -s /opt/compleasm/lib/compleasm_db.py /opt/compleasm/bin/compleasm-db; \
    ln -s /opt/compleasm/lib/compleasm_smoke.py /opt/compleasm/bin/compleasm-smoke; \
    chmod 755 /opt/compleasm/lib/*.py; \
    echo 'c2615b6ec8b7a65d70ab5c995180e16d5d8b9898b8ff69e620cddb8e9e7f91f5  /opt/compleasm/share/file_versions.tsv' | sha256sum -c -

USER root
WORKDIR /root

RUN set -eux; \
    { \
      printf "upstream_repo=https://github.com/huangnengCSU/compleasm\n"; \
      printf "upstream_tag=v%s\n" "${COMPLEASM_VERSION}"; \
      printf "upstream_commit=%s\n" "${COMPLEASM_COMMIT}"; \
      printf "source_sha256=%s\n" "${COMPLEASM_SOURCE_SHA256}"; \
      printf "target_arch=%s\n" "${TARGETARCH}"; \
    } > /opt/compleasm/share/doc/compleasm/SOURCE; \
    compleasm --version 2>&1 | grep -Fx "compleasm ${COMPLEASM_VERSION}" >/dev/null; \
    compleasm --help 2>&1 | grep -F "Compleasm modules help" >/dev/null; \
    compleasm run --help 2>&1 | grep -F -- "--odb" >/dev/null; \
    compleasm protein --help 2>&1 | grep -F "usage: compleasm protein" >/dev/null; \
    miniprot --version 2>&1 | grep -F "${MINIPROT_VERSION}" >/dev/null; \
    hmmsearch -h 2>&1 | grep -F "HMMER ${HMMER_VERSION}" >/dev/null; \
    run_sepp.py -h 2>&1 | grep -F "usage: run_sepp.py" >/dev/null; \
    command -v pplacer >/dev/null; \
    command -v guppy >/dev/null; \
    command -v java >/dev/null; \
    python -c 'from importlib.metadata import version; import compleasm, dendropy, pandas, sepp; assert version("compleasm") == "0.2.10"; assert version("sepp") == "4.5.6"; assert version("DendroPy") == "5.0.8"; assert version("pandas") == "2.2.3"'

RUN set -eux; \
    tmp=/tmp/taf-compleasm-build; \
    rm -rf "${tmp}"; \
    mkdir -p "${tmp}"; \
    printf "geneat1 type 2 100\n" > "${tmp}/odb10.lengths"; \
    printf "gene 100 5\n" > "${tmp}/odb12.2.lengths"; \
    python -c 'from compleasm import load_length_cutoff; a=load_length_cutoff("/tmp/taf-compleasm-build/odb10.lengths", "odb10"); b=load_length_cutoff("/tmp/taf-compleasm-build/odb12.2.lengths", "odb12.2"); assert a["geneat1"] == {"length": 100.0, "sigma": 2.0}; assert b["gene"] == {"length": 100.0, "sigma": 5.0}'; \
    printf ">chr1\nATGAAAACCGCTTACATTGCTAAACAACGTCAAATTTCTTTTGTTAAATCTCATTTTTCTCGTCAACTGGAAGAACGTCTGGGTCTGATTGAAGTTCAAGCTAATAAT\n" > "${tmp}/genome.fa"; \
    printf ">prot1\nMKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQANN\n" > "${tmp}/proteins.faa"; \
    compleasm miniprot -a "${tmp}/genome.fa" -p "${tmp}/proteins.faa" -o "${tmp}/miniprot-out" -t 1 >/dev/null; \
    test -s "${tmp}/miniprot-out/miniprot_output.gff"; \
    test -e "${tmp}/miniprot-out/miniprot.done"; \
    rm -rf "${tmp}"

ENV TAFFISH_ENV=TAFFISH
ENV TAFFISH_NAME=compleasm
