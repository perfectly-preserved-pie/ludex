# Xenosaga archive coverage

Project Zohar 0.2.1 · North America. Each original path matched an exported file of the expected unpacked size. Raw counts include container members. Other counts measure files in each export folder, including sidecars.

| Disc | Release | VER | Original | Raw | Models | Textures | Sounds | Movies | Text CSV | Tables | Field scripts | Outlines |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| x1d1 | SLUS-20469 | 1.0 | 9188 | 25786 | 7724 | 79180 | 14089 | 242 | 491 | 36 | 386 | 209 |
| x2d1 | SLUS-20892 | 1.00 | 8838 | 26818 | 7204 | 61265 | 5230 | 77 | 426 | 25 | 352 | 214 |
| x2d2 | SLUS-21133 | 1.00 | 8797 | 26777 | 7204 | 61265 | 5227 | 82 | 431 | 25 | 352 | 214 |
| x3d1 | SLUS-21389 | 1.00 | 13516 | 39371 | 3802 | 17666 | 11085 | 18 | 831 | 27 | 647 | 260 |
| x3d2 | SLUS-21417 | 1.00 | 11576 | 37429 | 3802 | 17609 | 9185 | 3 | 815 | 27 | 647 | 260 |

All images are structurally complete. Four match the conversion catalog. The uncensored English dub of III D2 has modified common and story directories. VER comes from SYSTEM.CNF. Per-image SHA-256, command histories and tool fingerprints are in the private manifest.

| Episode | Identical raw paths | Changed | Only D1 | Only D2 | Shared field scripts |
|---|---:|---:|---:|---:|---:|
| x2 | 26587 | 0 | 231 | 190 | 352 |
| x3 | 35514 | 205 | 3652 | 1710 | 647 |

## Player guide

Rooms include the forest connector. Field records count distinct scene and pickup keys, so a return visit can repeat an item. Rewards count positive script references grouped by room and item. A stock list or battle slot can exist without a verified encounter or shop location.

| Episode | Named items | Rooms | Mapped | Field records | Field pins | Rewards | Stock lists | Drop slots | Steal slots | Unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 446 | 232 | 232 | 551 | 547 | 69 | 18 | 137 | 0 | 12 |
| 2 | 221 | 118 | 118 | 183 | 183 | 97 | 0 | 213 | 0 | 0 |
| 3 | 545 | 151 | 151 | 329 | 321 | 51 | 25 | 234 | 84 | 129 |

Episode II uses a shared drop and steal pool. The guide shows its base rates. Unresolved counts include placeholders, dangling transitions, invalid quantities and out-of-bounds markers. The private problem table records empty collision sections and open boundaries separately. Indirect calls are retained in instruction. Full quest chains, exact story gates and floor assignments remain incomplete.

## Item and ability details

Additional details count decoded facts, original effect summaries or related ability links. Basic names, types and prices are excluded from this count.

| Episode | Named abilities | Abilities with additional details | Named items | Items with additional details |
|---|---:|---:|---:|---:|
| 1 | 345 | 345 | 446 | 311 |
| 2 | 445 | 361 | 221 | 85 |
| 3 | 753 | 661 | 545 | 500 |

Episode I skill and Ether summaries use the separate help tables and battle logic. Some item help entries resolve to flavor text or mechanics that the guide does not yet interpret. Episodes II and III expose descriptions in the exported tables. The guide extracts supported facts and keeps other entries on their decoded fields.
