# The clickable map

This branch holds only the web page of the map. The map itself is in `docs/map` on the `main` branch.

To make the page again, run this from the `main` branch and replace `index.html` here with the new one:

```bash
npx likec4@1.62.0 build docs/map -o map-page --output-single-file --use-hash-history --no-build-webcomponent -t "Dellivery NDR Rescue: the map"
```
