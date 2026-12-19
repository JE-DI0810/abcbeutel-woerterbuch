"""WWD1 wie Lexikon.swift: minimierter azyklischer Wortgraph, dann Breitensuche."""
from array import array
from itertools import zip_longest
from struct import pack, unpack_from
import sys
from quellen import ALPHABET, NAMES

CODES = {ord(c):i for i,c in enumerate(ALPHABET)}

def inputs(root):
    base = root/'Woerterbuch'
    return ([base/'abgeglichen'/f'{name}.txt' for name in NAMES] +
            [base/'haeufigkeit/noten'/f'note{i}.txt' for i in range(1,7)])

def graph(words):
    # Die offene Kette enthält nur Präfixe des vorigen Wortes.
    nodes, registry, stack = [], {}, [[False]]
    prev = b''
    def close(depth):
        while len(stack)-1 > depth:
            item = stack.pop()
            sig = tuple(item)
            idx = registry.setdefault(sig,len(nodes))
            if idx == len(nodes):
                nodes.append(item)
            stack[-1].append((prev[len(stack)-1], idx))
    for word in words:
        cur = word.translate(CODES).encode('ascii')
        if not cur or max(cur)>=len(ALPHABET) or cur<=prev or any(c not in ALPHABET for c in word):
            raise ValueError(f'Ungültig, doppelt oder unsortiert: {word!r}')
        same = 0
        for a,b in zip(prev,cur):
            if a != b:
                break
            same += 1
        close(same)
        stack.extend([False] for _ in cur[same:])
        stack[-1][0] = True
        prev = cur
    close(0)
    root = len(nodes)
    nodes.append(stack[0])
    order, offsets, size = [], {}, 1
    def add(idx):
        nonlocal size
        if idx not in offsets and len(nodes[idx])>1:
            offsets[idx] = size
            order.append(idx)
            size += len(nodes[idx])-1
    add(root)
    for idx in order:
        for _,child in nodes[idx][1:]:
            add(child)
    if size >= 1<<25:
        raise ValueError('Zu viele Kanten für WWD1')
    data = array('I',[offsets.get(root,0)<<7])
    for idx in order:
        for j,(letter,child) in enumerate(nodes[idx][1:],1):
            data.append(letter | (nodes[child][0]<<5) | ((j==len(nodes[idx])-1)<<6)
                        | (offsets.get(child,0)<<7))
    if data.itemsize!=4 or len(data)!=size:
        raise RuntimeError('Kantenformat nicht unterstützt')
    if sys.byteorder!='little':
        data.byteswap()
    return pack('<I',size)+data.tobytes()

def decode(data):
    if data[:4]!=b'WWD1' or unpack_from('<I',data,4)[0]!=10:
        raise ValueError('WWD1 mit zehn Graphen erwartet')
    pos = 8
    for _ in range(10):
        count = unpack_from('<I',data,pos)[0]
        pos += 4
        edges = array('I',data[pos:pos+4*count])
        if sys.byteorder!='little':
            edges.byteswap()
        pos += 4*count
        def walk(i,prefix):
            while i:
                edge = edges[i]
                word = prefix+ALPHABET[edge&31]
                if edge&32:
                    yield word
                if edge>>7:
                    yield from walk(edge>>7,word)
                if edge&64:
                    return
                i += 1
        yield walk(edges[0]>>7,'')
    if pos!=len(data):
        raise ValueError('Dateilänge stimmt nicht')

def build(root):
    dst = root/'Wortwerk/Ressourcen/woerterbuch.wwd'
    dst.parent.mkdir(parents=True,exist_ok=True)
    paths = inputs(root)
    def read(path):
        return sorted(path.read_text(encoding='utf-8').splitlines())
    counts = {}
    with dst.open('xb') as f:
        f.write(b'WWD1'+pack('<I',len(paths)))
        for path in paths:
            words = read(path)
            counts[path.stem] = len(words)
            f.write(graph(words))
    for path,restored in zip(paths,decode(dst.read_bytes()),strict=True):
        if any(a!=b for a,b in zip_longest(read(path),restored)):
            raise ValueError('Rücklesefehler: '+str(path))
    return counts
