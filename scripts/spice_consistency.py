"""Verify an unchanged SPICE subcircuit before using a serialized comparison copy.

Use the approved deck for the representation being checked. Intentional changes
and extracted representations require their own references.
"""
import argparse
from pathlib import Path
import re


def logical_lines(text):
    """Join physical continuation lines, including indented Xschem continuations."""
    statements = []
    for line_number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if re.match(r"(?i)^\*\*\s*\.(subckt|ends)\b", line):
            line = line[2:].lstrip()
        if not line or line.startswith("*"):
            continue
        if line.startswith("+"):
            if not statements or re.match(r"(?i)^\.ends\b", statements[-1]):
                raise ValueError(f"Orphan continuation at line {line_number}")
            statements[-1] += " " + line[1:].strip()
        else:
            statements.append(line)
    return statements


def subcircuit(text, cell):
    """Return the ordered interface and logical statements for one named cell."""
    statements = logical_lines(text)
    starts = [i for i, line in enumerate(statements)
              if line.lower().split()[:2] == [".subckt", cell.lower()]]
    if len(starts) != 1:
        raise ValueError(f"Expected one .subckt {cell}, found {len(starts)}")
    start = starts[0]
    for end in range(start + 1, len(statements)):
        directive, *args = statements[end].lower().split()
        if directive == ".subckt":
            break
        if directive == ".ends":
            if args and args != [cell.lower()]:
                raise ValueError(f".ends does not match {cell}")
            return statements[start].split()[2:], statements[start + 1:end]
    raise ValueError(f"No matching .ends for {cell}")


def signature(text, cell):
    pins, statements = subcircuit(text, cell)
    devices, directives = {}, []
    for line in statements:
        tokens = tuple(re.findall(r'"[^"]*"|\'[^\']*\'|[^\s"\']+', line))
        tokens = tuple(t if t.startswith(('"', "'")) else t.lower() for t in tokens)
        if tokens[0].startswith("."):
            directives.append(tokens)
        else:
            if tokens[0] in devices:
                raise ValueError(f"Duplicate instance {tokens[0]} in {cell}")
            devices[tokens[0]] = tokens[1:]
    return tuple(p.lower() for p in pins), devices, directives


def assert_consistent(reference, comparison, cell, comparison_cell=None):
    """Require the same statements per instance, including explicit m/mult/nf."""
    pins, devices, directives = signature(reference, cell)
    other_pins, other_devices, other_directives = signature(comparison, comparison_cell or cell)
    differences = []
    if pins != other_pins:
        differences.append(f"ordered interface {pins} != {other_pins}")
    if directives != other_directives:
        differences.append("subcircuit directives differ")
    for name in sorted(devices.keys() | other_devices.keys()):
        if devices.get(name) != other_devices.get(name):
            differences.append(f"{name}: {devices.get(name)} != {other_devices.get(name)}")
    if differences:
        raise ValueError("SPICE comparison failed\n" + "\n".join(differences))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("comparison", type=Path)
    parser.add_argument("cell")
    args = parser.parse_args()
    try:
        assert_consistent(args.reference.read_text(), args.comparison.read_text(), args.cell)
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")
    print(f"SPICE consistency passed for {args.cell}")


if __name__ == "__main__":
    main()
