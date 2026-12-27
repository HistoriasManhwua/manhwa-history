#!/usr/bin/env python3
"""Maqueta el libro: PDF interior 6 x 9 pulgadas (XeLaTeX) y EPUB para Kindle (pandoc).
Uso: python herramientas/maquetar.py historias/<historia>
Lee libro/NN.md, la biblia (título) y libro_frases.json (frases de inicio de Adrian, opcional: {"1": "frase", ...}).
Salida: libro/maqueta/libro.pdf, libro.epub y libro.tex.
"""
import json, os, re, sys, glob, subprocess

def esc(t):
    t = t.replace("\\", r"\textbackslash{}")
    for a, b in [("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"), ("_", r"\_"), ("{", r"\{"), ("}", r"\}"),
                 ("~", r"\textasciitilde{}"), ("^", r"\textasciicircum{}")]:
        t = t.replace(a, b)
    t = t.replace("...", "…").replace("—", ",")
    t = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", t)
    t = re.sub(r"\*(.+?)\*", r"\\emph{\1}", t)
    return t

def main():
    hdir = sys.argv[1].rstrip("/"); ldir = f"{hdir}/libro"; out = f"{ldir}/maqueta"; os.makedirs(out, exist_ok=True)
    b = json.load(open(f"{hdir}/biblia.json", encoding="utf-8"))
    titulo = b["titulo"]; autor = "Adrian Sánchez S."; autor_completo = "Adrian Sánchez Samaniego"
    frases = {}
    fp = f"{hdir}/libro_frases.json"
    if os.path.exists(fp):
        frases = json.load(open(fp, encoding="utf-8"))
    caps = []
    for f in sorted(glob.glob(f"{ldir}/[0-9][0-9].md")):
        lines = open(f, encoding="utf-8").read().strip().split("\n")
        m = re.match(r"##\s*Capítulo\s*(\d+)\.\s*(.*)", lines[0])
        n, tit = int(m.group(1)), m.group(2).strip()
        paras = [p.strip() for p in re.split(r"\n\s*\n", "\n".join(lines[1:])) if p.strip()]
        caps.append((n, tit, paras))
    # ---------- LaTeX ----------
    tex = [r"""\documentclass[11pt,twoside,openright]{book}
\usepackage[paperwidth=6in,paperheight=9in,inner=0.8in,outer=0.6in,top=0.75in,bottom=0.8in,footskip=0.4in]{geometry}
\usepackage{fontspec}
\setmainfont{Crimson Text}[BoldFont={Crimson Text SemiBold}]
\usepackage{polyglossia}\setdefaultlanguage{spanish}
\usepackage{microtype}
\usepackage{fancyhdr}\pagestyle{fancy}\fancyhf{}\fancyfoot[C]{\small\thepage}\renewcommand{\headrulewidth}{0pt}
\fancypagestyle{plain}{\fancyhf{}\fancyfoot[C]{\small\thepage}\renewcommand{\headrulewidth}{0pt}}
\linespread{1.25}\setlength{\parindent}{1.4em}\setlength{\parskip}{0pt}
\tolerance=2000\emergencystretch=3em\hbadness=10000
\widowpenalty=10000\clubpenalty=10000\raggedbottom
\usepackage{titlesec}\usepackage{graphicx}
\makeatletter\def\cleardoublepage{\clearpage\if@twoside\ifodd\c@page\else\thispagestyle{empty}\vspace*{\fill}\begin{center}\includegraphics[width=0.34\textwidth]{trebol.png}\end{center}\vspace*{\fill}\newpage\fi\fi}\makeatother
\titleformat{\chapter}[display]{\centering}{\normalsize\scshape Capítulo \thechapter}{0.8em}{\LARGE}
\titlespacing*{\chapter}{0pt}{1.2in}{0.5in}
\newcommand{\frase}[1]{\begin{flushright}\begin{minipage}{0.78\textwidth}\raggedleft\itshape #1\\[0.3em]\upshape\small AdrianS\end{minipage}\end{flushright}\vspace{0.4in}}
\begin{document}
\frontmatter\pagestyle{empty}
\begin{titlepage}\centering\vspace*{2.6in}{\Huge """ + esc(titulo) + r"""\par}\vfill\noindent\includegraphics[width=0.55in]{trebol.png}\hfill\reflectbox{\includegraphics[width=0.55in]{trebol.png}}\par\end{titlepage}
\vspace*{\fill}{\small\noindent """ + esc(titulo) + r"""\\[0.4em]© 2027 """ + esc(autor_completo) + r""". Todos los derechos reservados.\\[0.6em]
Ninguna parte de esta obra puede reproducirse sin permiso escrito del autor.\\[0.6em]
Esta es una obra de ficción. Los nombres, personajes y lugares son producto de la imaginación del autor.\\[1.2em]
Revisión y edición: AURZANE\par}
\cleardoublepage\mainmatter\pagestyle{fancy}
"""]
    for n, tit, paras in caps:
        tex.append(r"\chapter{" + esc(tit) + "}")
        fr = frases.get(str(n))
        tex.append(r"\frase{" + (r"\\".join(esc(x) for x in fr.split("\n")) if fr else r"[FRASE DE ADRIAN]") + "}")
        for i, p in enumerate(paras):
            tex.append((r"\noindent " if i == 0 else "") + esc(p.replace("\n", " ")) + "\n")
    tex.append(r"\end{document}")
    open(f"{out}/libro.tex", "w", encoding="utf-8").write("\n".join(tex))
    import shutil
    if os.path.exists(f"{hdir}/libro_trebol.png"): shutil.copy(f"{hdir}/libro_trebol.png", f"{out}/trebol.png")   # trébol apagado: páginas en blanco y portadilla
    for _ in range(2):
        subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", "libro.tex"], cwd=out,
                       stdout=subprocess.DEVNULL, check=True)
    # ---------- EPUB ----------
    md = [f"% {titulo}\n% {autor}\n"]
    for n, tit, paras in caps:
        md.append(f"# Capítulo {n}. {tit}\n")
        fr = frases.get(str(n)) or "[FRASE DE ADRIAN]"
        md.append("::: frase\n" + "\\\n".join(f"*{x}*" for x in fr.split("\n")) + "\n\nAdrianS\n:::\n")
        md += [p.replace("\n", " ") + "\n" for p in paras]
    open(f"{out}/libro_epub.md", "w", encoding="utf-8").write("\n".join(md))
    css = f"{out}/epub.css"
    open(css, "w").write("p{text-indent:1.4em;margin:0;text-align:justify;line-height:1.35}"
                         "h1+div p, h1+p{text-indent:0}.frase{text-align:right;margin:1em 0 2em 20%}.frase p{text-indent:0}"
                         "h1{text-align:center;font-weight:normal;margin:2em 0 1em}")
    portada = f"{hdir}/portada_libro.png"
    cmd = ["pandoc", f"{out}/libro_epub.md", "-o", f"{out}/libro.epub", "--css", css, "-M", "lang=es",
           "--split-level=1", "--toc", "-M", "toc-title=Índice"]
    if os.path.exists(portada):
        cmd += ["--epub-cover-image", portada]
    subprocess.run(cmd, check=True)
    # PDF completo para leer y compartir: portada + interior + contraportada (para KDP se suben por separado)
    contra = f"{hdir}/contraportada_libro.png"
    if os.path.exists(portada) and os.path.exists(contra):
        for img, pdf in ((portada, "portada.pdf"), (contra, "contraportada.pdf")):
            subprocess.run(["img2pdf", img, "--pagesize", "6inx9in", "--fit", "fill", "-o", f"{out}/{pdf}"], check=True)
        subprocess.run(["pdfunite", f"{out}/portada.pdf", f"{out}/libro.pdf", f"{out}/contraportada.pdf", f"{out}/libro_completo.pdf"], check=True)
    r = subprocess.run(["pdfinfo", f"{out}/libro.pdf"], capture_output=True, text=True).stdout
    print(re.search(r"Pages:\s+\d+", r).group(0) if r else "")

if __name__ == "__main__":
    main()
