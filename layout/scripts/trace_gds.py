"""Trace labeled conductor components using GDS polygons and a process map."""

from collections import defaultdict

import klayout.db as db


class PhysicalNets:
    def __init__(self, path, cell, process):
        self.layout = db.Layout()
        self.layout.read(str(path))
        top = self.layout.cell(cell)
        self.dbu = self.layout.dbu
        self.process = process
        self.regions = {}
        self.parts = {}
        self.links = defaultdict(set)
        region = {name: self._region(top, number) for name, number in process["layers"].items()}
        active, gate = process["channel"]
        self.channels = region[active] & region[gate]
        region[active] -= region[gate]
        for layer, geometry in region.items():
            self.regions[layer] = geometry.merged()
            self.parts[layer] = list(self.regions[layer].each())
        for cut, sides in process["cuts"].items():
            for i, shape in enumerate(self.parts[cut]):
                matches = [[(layer, j) for layer in side for j, conductor in enumerate(self.parts[layer])
                            if shape.bbox().overlaps(conductor.bbox())
                            and not (db.Region(shape) & db.Region(conductor)).is_empty()]
                           for side in sides]
                if all(matches):
                    for target in (*matches[0], *matches[1]):
                        self.links[cut, i].add(target)
                        self.links[target].add((cut, i))
        self.ports = {}
        for metal, layer in process["labels"].items():
            index = self.layout.find_layer(*layer)
            if index is None:
                continue
            for shape in top.shapes(index).each():
                if shape.is_text():
                    label = shape.text
                    point = label.trans.disp
                    shapes = self.at(metal, point)
                    if len(shapes) != 1 or label.string in self.ports:
                        raise ValueError(f"Ambiguous physical label {label.string}")
                    self.ports[label.string] = (shapes[0], point)

    def _region(self, top, layer):
        index = self.layout.find_layer(*layer)
        return db.Region() if index is None else db.Region(top.begin_shapes_rec(index))

    def at(self, layer, point):
        return [(layer, i) for i, shape in enumerate(self.parts[layer]) if shape.inside(point)]

    def trace(self, seed):
        visited = set()
        stack = [seed]
        while stack:
            node = stack.pop()
            if node not in visited:
                visited.add(node)
                stack.extend(self.links[node] - visited)
        return visited
