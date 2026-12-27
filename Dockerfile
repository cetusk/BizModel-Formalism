# BizModel-Formalism TeX Live build environment
# Mirrors .github/workflows/build.yml (LuaLaTeX + Noto CJK + make4ht + poppler-utils)
FROM texlive/texlive:latest

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      fonts-noto-cjk \
      fonts-noto-cjk-extra \
      mupdf-tools \
      poppler-utils \
      python3 && \
    fc-cache -fv > /dev/null && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /work
