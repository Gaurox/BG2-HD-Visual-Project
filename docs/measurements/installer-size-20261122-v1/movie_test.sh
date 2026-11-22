cd /g/AI/BG2_Upscale
S="C:/Users/Adrien/AppData/Local/Temp/claude/3f4eb2858c173f48/1dc81642-0c16-4481-8e67-5e612f2a4b43/scratchpad/mv"
declare -A SRC
SRC[intro]="video/final/intro-30fps-20261111-v1/INTRO/default/INTRO-default-1080p30-native-audio.mkv"
SRC[outro]="video/final/outro-seedvr-apollo30-20261112-v1/OUTRO/default/OUTRO-default-1080p30-master.mkv"
for n in intro outro; do
  ffmpeg -v error -y -ss 40 -t 15 -i "${SRC[$n]}" -an -c:v libx264 -crf 0 -preset veryfast "$S/$n-ref.mkv"
  for br in 8M 5M 3.5M 2.5M; do
    ffmpeg -v error -y -i "$S/$n-ref.mkv" -c:v libvpx -b:v $br -maxrate $br -minrate 0 -crf 8 -cpu-used 3 -auto-alt-ref 1 -lag-in-frames 16 -pix_fmt yuv420p "$S/$n-vp8-$br.webm"
    sz=$(stat -c %s "$S/$n-vp8-$br.webm")
    r=$(ffmpeg -v info -i "$S/$n-vp8-$br.webm" -i "$S/$n-ref.mkv" -lavfi "[0:v][1:v]ssim;[0:v][1:v]psnr" -f null - 2>&1 | grep -E "SSIM All|PSNR.*average" | sed 's/.*All:\([0-9.]*\).*/ssim \1/; s/.*average:\([0-9.]*\).*/psnr \1/' | tr '\n' ' ')
    echo "$n vp8 $br size=$sz $r"
  done
  for crf in 38; do
    ffmpeg -v error -y -i "$S/$n-ref.mkv" -c:v libvpx-vp9 -b:v 0 -crf $crf -cpu-used 4 -row-mt 1 -pix_fmt yuv420p "$S/$n-vp9-$crf.webm"
    sz=$(stat -c %s "$S/$n-vp9-$crf.webm")
    r=$(ffmpeg -v info -i "$S/$n-vp9-$crf.webm" -i "$S/$n-ref.mkv" -lavfi "[0:v][1:v]ssim;[0:v][1:v]psnr" -f null - 2>&1 | grep -E "SSIM All|PSNR.*average" | sed 's/.*All:\([0-9.]*\).*/ssim \1/; s/.*average:\([0-9.]*\).*/psnr \1/' | tr '\n' ' ')
    echo "$n vp9 crf$crf size=$sz $r"
  done
done
