"""Dung 1995 grounded semantics for deterministic abstract argumentation graphs."""

from __future__ import annotations


def grounded_labelling(arguments, attacks):
    """Return {argument: in|out|undecided} for the grounded extension.

    arguments: iterable of hashable ids.
    attacks: iterable of (attacker, target) pairs; both endpoints must be arguments.
    """
    nodes = set(arguments)
    attackers = {node: set() for node in nodes}
    for attacker, target in attacks:
        if attacker not in nodes or target not in nodes:
            raise ValueError("attack endpoint is not an argument")
        attackers[target].add(attacker)
    accepted = set()
    rejected = set()
    changed = True
    while changed:
        changed = False
        new_in = {
            node
            for node in nodes - accepted - rejected
            if attackers[node] <= rejected
        }
        new_out = {
            node
            for node in nodes - accepted - rejected
            if attackers[node] & accepted
        }
        if new_in or new_out:
            changed = True
            accepted |= new_in
            rejected |= new_out
    labels = {}
    for node in nodes:
        if node in accepted:
            labels[node] = "in"
        elif node in rejected:
            labels[node] = "out"
        else:
            labels[node] = "undecided"
    return labels


def grounded_extension(arguments, attacks):
    """Return the set of arguments accepted by the grounded semantics."""
    labels = grounded_labelling(arguments, attacks)
    return {node for node, label in labels.items() if label == "in"}
