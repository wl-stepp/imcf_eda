
# 0.0 for loading in napari
merge = np.zeros([int(np.sqrt(viewer.layers[0].data.shape[0]))*x for x in viewer.layers[0].data.shape][1:])
seq = list(useq.MDASequence(grid_plan={"fov_width": 1, "fov_height": 1, "height": int(np.sqrt(viewer.layers[0].data.shape[0])), "width": int(np.sqrt(viewer.layers[0].data.shape[0])), "mode": "column_wise", "relative_to": "top_left"}))
for i, img in enumerate(viewer.layers[0].data):
    x , y = int(np.sqrt(viewer.layers[0].data.shape[0])) - int(seq[i].x_pos) -1,  abs(int(seq[i].y_pos)) 
    merge[(y)*viewer.layers[0].data.shape[1]:(y+1)*viewer.layers[0].data.shape[1],
          x*viewer.layers[0].data.shape[2]:(x + 1)*viewer.layers[0].data.shape[2]] = img
viewer.add_image(merge)




# Get metadata in napari for loaded zarr storage in napari terminal
import json
from pathlib import Path
with open(Path(viewer.layers[0].source.path) / "eda_meta.json","r") as file:
    metadata = json.load(file)



# Better version to distribute stuff in napari
# This should also be easier to adjust for overlap for example

#ATTENTION: Napari caches these datastores. That can become weird if data is overwritten
import useq, json, pathlib
from napari.experimental import link_layers
scale = 2

with open(pathlib.Path(viewer.layers[0].source.path) / "p0/.zattrs","r") as file:
    metadata = json.load(file)
with open(pathlib.Path(viewer.layers[0].source.path) / "eda_seq.json", "w") as file:
    json.dump(metadata["useq_MDASequence"], file)
seq = useq.MDASequence().from_file(pathlib.Path(viewer.layers[0].source.path) / "eda_seq.json")
grid_pos = seq.grid_plan.iter_grid_positions()
layers = []
for i, img in enumerate(range(viewer.layers[0].data.shape[0])):
    pos = next(grid_pos)
    x = pos.x / metadata["frame_meta"][0]["PixelSizeUm"] * scale
    y = - pos.y / metadata["frame_meta"][0]["PixelSizeUm"] * scale
    print(x,y)
    layer = viewer.add_image(viewer.layers[0].data[img], colormap=viewer.layers[0].colormap)
    layer.translate = [x, y]
    layer.rotate = 90
    layer.scale = [scale, scale]
    layers.append(layer)
link_layers(layers)