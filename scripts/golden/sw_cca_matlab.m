% sw_cca_matlab.m -- time the advisor's MATLAB centroiding step,
% Tracker.getCentroids (imbinarize(rgb2gray(I), 0.1) + regionprops), on the
% frames of the software-only benchmark (docs/evaluation_results.md, section 4).
% Needs the Image Processing Toolbox.
%
% From the repo root:
%   matlab -batch "addpath('original_matlab','scripts/golden'); sw_cca_matlab('results/sw_frames.bin')"
%
% Frames file: scripts/sw_cca_frames.py ("SWCC", count, width, height as
% uint32 little-endian, then RGB frames, row-major, 3 bytes per pixel).

function sw_cca_matlab(frames_file, reps)
    if nargin < 2
        reps = 10;
    end
    T = 0.1;    % binarizationThreshold in original_matlab/Tracker.m

    f = fopen(frames_file, 'r', 'ieee-le');
    magic = fread(f, 4, '*char')';
    assert(strcmp(magic, 'SWCC'), 'not a frames file');
    hdr = fread(f, 3, 'uint32');
    [count, w, h] = deal(hdr(1), hdr(2), hdr(3));

    times = zeros(count, reps);
    for i = 1:count
        raw = fread(f, w * h * 3, '*uint8');
        I = permute(reshape(raw, 3, w, h), [3 2 1]);    % h x w x 3
        Tracker.getCentroids(I, T);                     % warm-up, not timed
        for r = 1:reps
            t0 = tic;
            C = Tracker.getCentroids(I, T);
            times(i, r) = toc(t0);
        end
        fprintf('frame %d: %d centroids\n', i - 1, size(C, 1));
    end
    fclose(f);

    ms = times(:) * 1e3;
    fprintf('%d frames x %d reps, %dx%d, getCentroids ms min/mean/max: %.3f/%.3f/%.3f\n', ...
            count, reps, w, h, min(ms), mean(ms), max(ms));
end
