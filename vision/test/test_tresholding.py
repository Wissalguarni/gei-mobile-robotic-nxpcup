import cv2
from vision.threshold import *
from vision.track_center_detection import *
from vision.constants import *

FILE_NAME = 'rasp_pi_test'

img = cv2.imread(f"{SRC_IMG_DIR}/{FILE_NAME}.jpg", cv2.IMREAD_GRAYSCALE)

img_cleaned = thresholding_noise_removal(img, blocksize=101, MIN_AREA=10000)

center_line = 300

center_col = find_track_center(img_cleaned, center_line)

# print(center_line)
# print(center_col)

size_cross = 20
width_cross = 3

img_cleaned[center_line-size_cross:center_line+size_cross, center_col-width_cross:center_col+width_cross] = 255
img_cleaned[center_line-width_cross:center_line+width_cross, center_col-size_cross:center_col+size_cross] = 255

cv2.imwrite(f"{DEST_IMG_DIR}/{FILE_NAME}_filtered.jpg", img_cleaned)

plt.imshow(img_cleaned, cmap='gray')
plt.axis('off')
plt.show()