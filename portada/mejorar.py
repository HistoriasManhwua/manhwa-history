import sys, torch, numpy as np, cv2, spandrel
m = spandrel.ModelLoader().load_from_file(sys.argv[1]).eval()
im = cv2.imread(sys.argv[2], cv2.IMREAD_COLOR)[:, :, ::-1].astype(np.float32) / 255
x = torch.from_numpy(np.ascontiguousarray(im.transpose(2, 0, 1)))[None]
with torch.no_grad():
    y = m(x)[0].clamp(0, 1).numpy().transpose(1, 2, 0)
cv2.imwrite(sys.argv[3], (y[:, :, ::-1] * 255).round().astype(np.uint8))
print(y.shape)
