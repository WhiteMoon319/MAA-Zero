// Explorer loads the PE icon group before MXU reads interface.json.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { Resvg } from '@resvg/resvg-js';
import { Data, NtExecutable, NtExecutableResource, Resource } from 'resedit';

const [, , source, destination] = process.argv;
const svg = readFileSync(new URL('../assets/MaaZero.svg', import.meta.url));
const sizes = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256];
const icons = sizes.map(size => {
    const png = new Resvg(svg, { fitTo: { mode: 'width', value: size } }).render().asPng();
    return Data.RawIconItem.from(png, size, size, 32);
});

const exe = NtExecutable.from(readFileSync(source));
const resources = NtExecutableResource.from(exe);
const groups = Resource.IconGroupEntry.fromEntries(resources.entries);
assert.ok(groups.length, 'MXU icon group missing');
for (const { id, lang } of groups) {
    Resource.IconGroupEntry.replaceIconsForResource(resources.entries, id, lang, icons);
}
resources.outputResource(exe);
const output = Buffer.from(exe.generate());

// Check the serialized directory, including the 256px icon encoded with width 0.
const { entries } = NtExecutableResource.from(NtExecutable.from(output));
const embedded = Resource.IconGroupEntry.fromEntries(entries);
assert.equal(embedded.length, groups.length);
for (const group of embedded) {
    assert.deepEqual(group.icons.map(icon => icon.width || 256), sizes);
    for (const [index, { iconID }] of group.icons.entries()) {
        const item = entries.find(e => e.type === 3 && e.id === iconID && e.lang === group.lang);
        assert.deepEqual(Buffer.from(item.bin), Buffer.from(icons[index].bin));
    }
}
writeFileSync(destination, output);
