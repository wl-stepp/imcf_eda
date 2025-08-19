import numpy as np
from vispy import scene
from vispy.scene import visuals
from vispy.scene.cameras import PanZoomCamera
from vispy.visuals.transforms import MatrixTransform

CLICK_DISTANCE = 50

class RotatedPanZoomCamera(PanZoomCamera):
    def __init__(self, rotation_angle=0, **kwargs):
        super().__init__(**kwargs)
        self._rotation_angle = rotation_angle
        self._setup_rotation()
        
    def _setup_rotation(self):
        """Apply rotation to the camera's view matrix"""
        angle_rad = np.radians(self._rotation_angle)
        
        # Create rotation matrix
        cos_a, sin_a = np.cos(angle_rad), np.sin(angle_rad)
        rotation_matrix = np.array([
            [-cos_a, -sin_a, 0, 0],
            [sin_a, -cos_a, 0, 0],
            [0, 0, 1, 0],
            [0, 0, 0, 1]
        ], dtype=np.float32)
        
        # Apply rotation to the view transform
        self.pre_transform = MatrixTransform(rotation_matrix)
        
    def set_rotation(self, angle):
        """Change the rotation angle"""
        self._rotation_angle = angle
        self._setup_rotation()
        self.view_changed()

    def pan(self, *args, **kwargs):
        """
        Override pan to account for coordinate system rotation.
        Pan movements need to be counter-rotated so they feel natural.
        """
        if len(args) >= 1:
            # Get the pan vector (in screen coordinates)
            pan_vec = args[0]
            if hasattr(pan_vec, '__len__') and len(pan_vec) >= 2:
                # Counter-rotate the pan vector to match the flipped rotation matrix
                angle_rad = -np.radians(self._rotation_angle)  # Negative to counter-rotate
                cos_a, sin_a = np.cos(angle_rad), np.sin(angle_rad)
                
                x, y = pan_vec[0], pan_vec[1]
                rotated_x = -cos_a * x + sin_a * y
                rotated_y = -sin_a * x - cos_a * y
                
                # Create new args with rotated pan vector
                new_args = list(args)
                new_args[0] = [rotated_x, rotated_y]
                args = tuple(new_args)
        
        # Call parent pan with rotated coordinates
        super().pan(*args, **kwargs)
    

class InteractiveCanvas:
    def __init__(self):
        # Create a canvas
        self.canvas = scene.SceneCanvas(self, keys='interactive', show=True)
        self.view = self.canvas.central_widget.add_view()
        self.view.camera = RotatedPanZoomCamera(rotation_angle=90)
        self.view.camera.elevation = 0  # Keep flat
        self.view.camera.flip = (False, True, False)

        # Add a scatter plot
        self.scatter = visuals.Markers(face_color='white', edge_color = 'red', size=10)
        self.view.add(self.scatter)

        # Add a polygon visual
        self.polygons = [visuals.Polygon(color=None, border_color='red', border_width=5)]
        self.view.add(self.polygons[0])
        self.current_poly = 0
        self.new_poly = False

        # List to store the points
        self.points = [[]]

        # Variable to keep track of dragging
        self.dragging_point = None

        # Connect the event handlers
        self.canvas.events.mouse_press.connect(self.on_mouse_press)
        self.canvas.events.mouse_release.connect(self.on_mouse_release)
        self.canvas.events.mouse_move.connect(self.on_mouse_move)
        self.canvas.events.mouse_double_click.connect(self.on_mouse_double_click)
        self.canvas.events.key_press.connect(self.on_key_press)

    def update_visuals(self):
        # Update scatter plot
        scatter_points = [x for xs in self.points for x in xs]
        if scatter_points:
            self.scatter.set_data(np.array(scatter_points))
        else:
            if hasattr(self, 'scatter') and self.scatter.parent is not None:
                self.scatter.parent = None
            self.scatter = visuals.Markers(face_color='white', edge_color = 'red', size=10)
            self.view.add(self.scatter)
        # Update polygon if there are enough points to form a polygon
        for poly, points in enumerate(self.points):
            if len(points) > 2:
                self.polygons[poly].pos = np.array(points)
                self.polygons[poly].update()
        self.canvas.update()

    def on_mouse_press(self, event):
        if event.button == 1:  # Left mouse button
            pos = event.pos
            tr = self.canvas.scene.node_transform(self.view.scene)
            pos = tr.map(event.pos)[:2]

            # Check if the click is near an existing point
            for ind, poly in enumerate(self.points):
                for i, p in enumerate(poly):
                    if np.linalg.norm(p - pos) < CLICK_DISTANCE:
                        self.dragging_point = [ind, i]
                        self.current_poly = ind
                        # Disable camera interaction while dragging
                        self.view.camera.interactive = False
                        break

    def on_mouse_release(self, event):
        if self.dragging_point is not None:
            # Enable camera interaction after dragging
            self.view.camera.interactive = True
        self.dragging_point = None

    def on_mouse_move(self, event):
        event
        if self.dragging_point is not None:
            pos = event.pos
            tr = self.canvas.scene.node_transform(self.view.scene)
            pos = tr.map(event.pos)[:2]
            self.points[self.dragging_point[0]][self.dragging_point[1]] = pos
            self.update_visuals()

    def on_mouse_double_click(self, event):
        print(event.pos)
        if event.button == 1:  # Left mouse button
            pos = event.pos
            tr = self.canvas.scene.node_transform(self.view.scene)
            pos = tr.map(event.pos)[:2]

            self.deleted_point = False
            # Check if the double-click is near an existing point
            for ind, poly in enumerate(self.points):
                for i, p in enumerate(poly):
                    if np.linalg.norm(p - pos) < CLICK_DISTANCE and len(self.points[ind])>3:
                        del self.points[ind][i]
                        self.deleted_point = True
                        self.update_visuals()
                        break
            if not self.deleted_point:
                # If not near an existing point, find the closest edge and add the new point
                if len(self.points[self.current_poly]) > 2 and not self.new_poly:
                    poly_index, insert_index = self.find_closest_edge(pos)
                    self.points[poly_index].insert(insert_index + 1, pos)
                elif self.new_poly:
                     self.points[-1].append(pos)
                     self.current_poly = len(self.points) - 1
                     self.new_poly = False
                else:
                    self.points[self.current_poly].append(pos)
                self.update_visuals()

    def bring_to_front(self, visual):
        # Remove and re-add the visual to bring it to the front
        self.view.remove(visual)
        self.view.add(visual)

    def on_key_press(self, event):
        if event.key == "A":
            self.points.append([])
            self.polygons.append(visuals.Polygon(color=None, border_color='red', border_width=5, parent=self.view.scene))
            # self.view.add(self.polygons[-1])
            self.new_poly = True
        elif event.key == "R":
            self.reset_polygons()

    def reset_polygons(self):
        for polygon in self.polygons:
            polygon.parent = None
        self.points = [[]]
        self.polygons = [visuals.Polygon(color=None, border_color='red', border_width=5)]
        self.view.add(self.polygons[0])
        self.current_poly = 0
        self.new_poly = False
        self.update_visuals()


    def find_closest_edge(self, point):
        min_distance = float('inf')
        min_index = -1
        poly_index = -1

        for p, poly in enumerate(self.points):
            num_points = len(poly)
            for i in range(num_points):
                p1 = self.points[p][i]
                p2 = self.points[p][(i + 1) % num_points]
                edge_vec = p2 - p1
                point_vec = point - p1
                edge_length = np.linalg.norm(edge_vec)
                proj_length = np.dot(point_vec, edge_vec / edge_length)
                closest_point = p1 + proj_length * edge_vec / edge_length
                distance = np.linalg.norm(point - closest_point)

                if distance < min_distance:
                    min_distance = distance
                    min_index = i
                    poly_index = p

        return poly_index, min_index


if __name__ == '__main__':
    import sys
    if sys.flags.interactive != 1:
        from vispy.app import run
        canvas = InteractiveCanvas()
        run()
