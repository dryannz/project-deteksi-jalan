import os, shutil, random

random.seed(42)

src_img = 'data/labeled/images'
src_lbl = 'data/labeled/labels'

# Ambil semua foto yang langsung ada di dalam images/ (bukan di subfolder)
files = [
    f for f in os.listdir(src_img)
    if f.endswith(('.jpg', '.png', '.jpeg'))
    and os.path.isfile(os.path.join(src_img, f))
]

random.shuffle(files)

n = len(files)
n_train = int(n * 0.8)
n_val   = int(n * 0.15)

split_map = (
    [(f, 'train') for f in files[:n_train]] +
    [(f, 'val')   for f in files[n_train:n_train+n_val]] +
    [(f, 'test')  for f in files[n_train+n_val:]]
)

# Buat subfolder labels jika belum ada
for split in ['train', 'val', 'test']:
    os.makedirs(f'{src_lbl}/{split}', exist_ok=True)

for fname, split in split_map:
    # Pindahkan foto
    shutil.move(
        os.path.join(src_img, fname),
        os.path.join(src_img, split, fname)
    )
    # Pindahkan label .txt yang sesuai
    lbl = fname.rsplit('.', 1)[0] + '.txt'
    lbl_path = os.path.join(src_lbl, lbl)
    if os.path.exists(lbl_path):
        shutil.move(lbl_path, os.path.join(src_lbl, split, lbl))

print(f"Total: {n} foto")
print(f"Train : {n_train}")
print(f"Val   : {n_val}")
print(f"Test  : {n - n_train - n_val}")