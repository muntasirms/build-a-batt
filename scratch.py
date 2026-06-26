from build123d import *

def test_serpentine():
    cx = 0.0
    start_y = 35.0
    h = 1.0
    width = 3.0
    amp = 2.0
    bends = 4

    pts_left = []
    pts_right = []
    seg_h = h / (bends + 1)
    
    pts_left.append((cx - width/2, start_y))
    pts_right.append((cx + width/2, start_y))
    
    for i in range(1, bends + 1):
        y = start_y + i * seg_h
        shift = amp if i % 2 == 1 else -amp
        pts_left.append((cx - width/2 + shift, y))
        pts_right.append((cx + width/2 + shift, y))
        
    pts_left.append((cx - width/2, start_y + h))
    pts_right.append((cx + width/2, start_y + h))
    
    pts_right.reverse()
    poly_pts = pts_left + pts_right + [pts_left[0]]
    
    with BuildSketch() as sketch:
        with BuildLine():
            Polyline(poly_pts)
        make_face()
    print("Faces:", len(sketch.faces()))

if __name__ == "__main__":
    test_serpentine()
