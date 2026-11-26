#!/usr/bin/env python3
"""Cronograma de estudos (terminal). Só biblioteca padrão; dados salvos em cronograma.json."""
from __future__ import annotations

import calendar
import json
import os
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

ARQUIVO = Path(os.environ.get("CRONOGRAMA_ARQUIVO", Path(__file__).with_name("cronograma.json")))

# Todos os textos ficam aqui; nada de texto fixo no restante do código.
T = {
    "app.titulo": "Cronograma de estudos",
    "app.ajuda": "[s] semana  [m] mês  [a] adicionar  [c N] concluir/desfazer  [r N] remover  [<] [>] navegar  [h] hoje  [q] sair",
    "hoje": " (hoje)",
    "agenda.vazio": "Dia livre! Que tal encaixar um bloco de estudo?",
    "progresso.texto": "{feitos} de {total} blocos concluídos.",
    "progresso.vazio": "Adicione seu primeiro bloco e comece a semana.",
    "progresso.inicio": "Bora! Cada bloco concluído conta.",
    "progresso.meio": "Já passou da metade, falta pouco!",
    "progresso.completo": "Semana completa! Você arrasou.",
    "form.titulo": "O que estudar? ",
    "form.dia": "Dia (dd/mm/aaaa) [hoje]: ",
    "form.inicio": "Início (HH:MM) [08:00]: ",
    "form.fim": "Fim (HH:MM) [09:00]: ",
    "form.erro_titulo": "Escreva o que você vai estudar.",
    "form.erro_formato": "Data ou hora inválida. Use dd/mm/aaaa e HH:MM.",
    "form.erro_horario": "O horário de fim precisa ser depois do início.",
    "form.ok": "Bloco #{id} adicionado.",
    "erro.id": "Não encontrei o bloco '{id}'.",
    "erro.comando": "Comando não reconhecido.",
}


def t(chave: str, **v) -> str:
    return T[chave].format(**v)


DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
         "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]

# Cores (verde e vermelho do IFPB como destaque); desliga se não for terminal ou NO_COLOR.
COR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
PALETA = ["32", "31", "33", "34", "35"]


def cor(txt: str, cod: str) -> str:
    return f"\033[{cod}m{txt}\033[0m" if COR else txt


def cor_do_titulo(titulo: str) -> str:
    h = 7
    for c in titulo.lower():
        h = (h * 31 + ord(c)) % 997
    return PALETA[h % len(PALETA)]


@dataclass
class Bloco:
    id: int
    titulo: str
    dia: str  # AAAA-MM-DD
    inicio: str  # HH:MM
    fim: str  # HH:MM
    concluido: bool = False


def carregar() -> list[Bloco]:
    try:
        return [Bloco(**b) for b in json.loads(ARQUIVO.read_text(encoding="utf-8"))]
    except (FileNotFoundError, json.JSONDecodeError, TypeError):
        return []


def salvar(blocos: list[Bloco]) -> None:
    ARQUIVO.write_text(json.dumps([asdict(b) for b in blocos], ensure_ascii=False, indent=2), encoding="utf-8")


def segunda(d: date) -> date:
    return d - timedelta(days=d.weekday())


def barra(feitos: int, total: int, larg: int = 24) -> str:
    n = round(larg * feitos / total) if total else 0
    return "█" * n + "░" * (larg - n)


def mensagem(feitos: int, total: int) -> str:
    if not total:
        return t("progresso.vazio")
    if feitos == total:
        return t("progresso.completo")
    return t("progresso.meio") if feitos * 2 >= total else t("progresso.inicio")


def linha(b: Bloco) -> str:
    marca = "x" if b.concluido else " "
    titulo = cor(b.titulo, "9;2" if b.concluido else cor_do_titulo(b.titulo))
    return f"#{b.id:<3}[{marca}] {b.inicio}-{b.fim}  {titulo}"


def semana(blocos: list[Bloco], ref: date) -> None:
    ini = segunda(ref)
    dias = [ini + timedelta(days=i) for i in range(7)]
    da_semana = [b for b in blocos if ini.isoformat() <= b.dia <= dias[-1].isoformat()]
    feitos = sum(b.concluido for b in da_semana)
    pct = round(100 * feitos / len(da_semana)) if da_semana else 0
    print(cor(f"Semana: {ini:%d/%m} – {dias[-1]:%d/%m}", "1;32"))
    print(f"{cor(barra(feitos, len(da_semana)), '32')} {pct}%")
    print(t("progresso.texto", feitos=feitos, total=len(da_semana)), mensagem(feitos, len(da_semana)))
    for d in dias:
        marca = cor(t("hoje"), "1;31") if d == date.today() else ""
        print(f"\n{DIAS[d.weekday()]} {d:%d/%m}{marca}")
        do_dia = sorted((b for b in blocos if b.dia == d.isoformat()), key=lambda b: b.inicio)
        if not do_dia:
            print("  " + t("agenda.vazio"))
        for b in do_dia:
            print("  " + linha(b))


def mes(blocos: list[Bloco], ref: date) -> None:
    print(cor(f"{MESES[ref.month - 1].capitalize()} de {ref.year}", "1;32"))
    print("".join(f"{d:^8}" for d in DIAS))
    for sem in calendar.monthcalendar(ref.year, ref.month):
        saida = ""
        for dia in sem:
            if not dia:
                saida += " " * 8
                continue
            d = date(ref.year, ref.month, dia)
            bs = [b for b in blocos if b.dia == d.isoformat()]
            feitos = sum(b.concluido for b in bs)
            txt = (f"{dia:>2} {feitos}/{len(bs)}" if bs else f"{dia:>2}").ljust(8)
            saida += cor(txt, "1;31") if d == date.today() else txt
        print(saida)


def ler_hora(prompt: str, padrao: str) -> str:
    return datetime.strptime(input(prompt).strip() or padrao, "%H:%M").strftime("%H:%M")


def adicionar(blocos: list[Bloco], ref: date) -> date:
    titulo = input(t("form.titulo")).strip()
    if not titulo:
        print(t("form.erro_titulo"))
        return ref
    try:
        s = input(t("form.dia")).strip()
        dia = datetime.strptime(s, "%d/%m/%Y").date() if s else date.today()
        ini, fim = ler_hora(t("form.inicio"), "08:00"), ler_hora(t("form.fim"), "09:00")
    except ValueError:
        print(t("form.erro_formato"))
        return ref
    if fim <= ini:
        print(t("form.erro_horario"))
        return ref
    novo_id = max((b.id for b in blocos), default=0) + 1
    blocos.append(Bloco(novo_id, titulo, dia.isoformat(), ini, fim))
    salvar(blocos)
    print(t("form.ok", id=novo_id))
    return dia


def passo(ref: date, modo: str, n: int) -> date:
    if modo == "s":
        return ref + timedelta(days=7 * n)
    primeiro = ref.replace(day=1)
    return (primeiro + timedelta(days=32)).replace(day=1) if n > 0 else (primeiro - timedelta(days=1)).replace(day=1)


def main() -> None:
    blocos, ref, modo = carregar(), date.today(), "s"
    print(cor(t("app.titulo"), "1;32"))
    while True:
        print()
        (semana if modo == "s" else mes)(blocos, ref)
        print("\n" + t("app.ajuda"))
        try:
            op, _, arg = input("> ").strip().lower().partition(" ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if op == "q":
            break
        elif op in ("s", "m"):
            modo = op
        elif op == "h":
            ref = date.today()
        elif op == "a":
            ref = adicionar(blocos, ref)
        elif op in ("<", ">"):
            ref = passo(ref, modo, -1 if op == "<" else 1)
        elif op in ("c", "r"):
            b = next((x for x in blocos if arg.isdigit() and x.id == int(arg)), None)
            if not b:
                print(t("erro.id", id=arg))
                continue
            if op == "c":
                b.concluido = not b.concluido
            else:
                blocos.remove(b)
            salvar(blocos)
        else:
            print(t("erro.comando"))


if __name__ == "__main__":
    main()