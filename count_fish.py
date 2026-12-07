#count fish in an echogram image with a trained YOLO model
#pass the image and weights in when running (python count_fish.py <image> --weights best.pt)
#add --labels <labels.txt> to score it, and --xmin 448 to only score the held out pings
import argparse
import math
from PIL import Image, ImageDraw
from ultralytics import YOLO
from common import read_yolo, report

#find the fish in one image, returns the image and its boxes (x0, y0, x1, y1) in pixels, also used by prelabel.py
def count(image, weights, conf=0.25, iou=0.3, surface_rows=0):
    im = Image.open(image).convert("RGB")

    #run at the image's own size (rounded up to a multiple of 32) so fish look the same size as in training
    #iou is the NMS cutoff, overlapping boxes past it get merged into the most confident one
    sz = int(math.ceil(max(im.size) / 32) * 32)
    r = YOLO(weights).predict(im, imgsz=sz, conf=conf, iou=iou, max_det=1000, device="cpu", verbose=False)[0]

    #skip anything in the noisy band at the top (off by default)
    #no extra filter for boxes inside other boxes, about 3% of labeled fish sit inside another fish so those can be real
    boxes = [tuple(b) for b in r.boxes.xyxy.tolist() if (b[1] + b[3]) / 2 > surface_rows]
    return im, boxes 

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--weights", required=True)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--labels")
    ap.add_argument("--iou", type=float, default=0.3, help="NMS overlap; lower merges more duplicates")
    ap.add_argument("--surface-rows", type=int, default=0, help="ignore detections centered in the top N rows")
    ap.add_argument("--xmin", type=float, default=0, help="only count fish right of this x (448 = held out pings)")
    ap.add_argument("--out", help="save a picture with the boxes drawn on")
    a = ap.parse_args()
    im, boxes = count(a.image, a.weights, a.conf, a.iou, a.surface_rows)

    #only keep fish right of xmin (the held out pings), judged by the box center
    inside = lambda b: (b[0] + b[2]) / 2 >= a.xmin
    boxes = [b for b in boxes if inside(b)]
    print(f"fish count (YOLO): {len(boxes)}")

    #score against the labels if given
    gt = [b for b in read_yolo(a.labels, *im.size) if inside(b)] if a.labels else []
    if a.labels:
        report("yolo", boxes, gt)

    #save an overlay, labels in green, predictions in yellow
    if a.out:
        d = ImageDraw.Draw(im)
        for b in gt: d.rectangle(b, outline=(0, 255, 0))
        for b in boxes: d.rectangle(b, outline=(255, 255, 0))
        if a.xmin: d.line([(a.xmin, 0), (a.xmin, im.size[1])], fill=(255, 255, 255))
        im.save(a.out)
