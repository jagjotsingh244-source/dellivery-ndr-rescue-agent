# The clickable maps

This branch holds only web pages. The code is on the `main` branch.

| Page | What it shows | Made with |
|---|---|---|
| [The code, step by step](https://jagjotsingh244-source.github.io/dellivery-ndr-rescue-agent/floorplan/) in `floorplan/` | Every part of the code, in the order things happen, and 11 stories that follow one parcel through it | [Floorplan](https://github.com/haydenschmitty/floorplan) 0.11.0. Its licences are in [`floorplan/licenses.txt`](floorplan/licenses.txt) |
| [The design map](https://jagjotsingh244-source.github.io/dellivery-ndr-rescue-agent/) in `index.html` | The 11 boxes of the design, with the reason behind every part | [LikeC4](https://likec4.dev) 1.62.0 |

Neither page updates by itself.

- **The code, step by step:** Floorplan reads the code and finds the parts and the links between them. The names, the order and the stories are written by hand on top of that. After a change in the code it has to be drawn again.
- **The design map:** its source is `docs/map` on the `main` branch. To make the page again, run this there and replace `index.html` here with the new one:

```bash
npx likec4@1.62.0 build docs/map -o map-page --output-single-file --use-hash-history --no-build-webcomponent -t "Dellivery NDR Rescue: the map"
```
