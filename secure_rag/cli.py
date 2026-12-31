"""Ligne de commande : `python -m secure_rag index DOSSIER` puis `python -m secure_rag ask "question" --role ROLE`."""

import argparse
import sys

from .answer import ask
from .index import SecureIndex
from .ingest import load_nodes


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="secure_rag", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    pi = sub.add_parser("index", help="indexer un dossier de documents")
    pi.add_argument("docs")
    pi.add_argument("--out", default="index.json")
    pa = sub.add_parser("ask", help="poser une question")
    pa.add_argument("question")
    pa.add_argument("--role", required=True, help="rôle de l'utilisateur (ex. : public, rh, technique, admin)")
    pa.add_argument("--index", default="index.json")
    pa.add_argument("-k", type=int, default=4)
    pa.add_argument("--local", action="store_true", help="forcer la réponse extractive, sans appel à Claude")
    args = p.parse_args(argv)

    if args.cmd == "index":
        nodes = load_nodes(args.docs)
        SecureIndex(nodes).save(args.out)
        print(f"{len(nodes)} extraits indexés dans {args.out}")
        return 0

    result = ask(SecureIndex.load(args.index), args.question, role=args.role, k=args.k, use_llm=False if args.local else None)
    print(result.text)
    if result.sources:
        print("\nSources :")
        print("\n".join(result.sources))
    for w in result.warnings:
        print(f"Attention : {w}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
