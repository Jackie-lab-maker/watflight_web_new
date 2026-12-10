# Zipline website replica

This local edition uses the HTML, React route data, styles, fonts, 3D model, animation code, and films that Zipline published on December 6, 2026. It contains 429 public route snapshots, including 299 job listings. [Live reference](https://www.zipline.com/)

## Open the site

On macOS, double-click **Open Preview.command**. It starts a local server on an available port and opens your browser.

For a fixed address, run the following in this folder with Python 3.9 or newer. The server uses the Python standard library.

```sh
python3 serve.py --port 4173
```

Open [the local homepage](http://127.0.0.1:4173/). Press **Control-C** in the server terminal to stop it.

## How the homepage moves

| Section | Implementation |
| --- | --- |
| Opening film | Desktop and mobile have separately composed movies and poster frames. The hero requests its movie after a one-second delay. The shared motion configuration uses a 750 ms transition with the easing curve `[0.16, 1, 0.3, 1]`. |
| Drone journey | Three.js renders a Draco-compressed glTF model with EXR environment lighting. Scroll progress drives position, rotation, scale, and delivery clips. Propeller and idle clips run on their own clock. The sequence has distinct desktop, tablet, and mobile poses. |
| Testimonial | The portrait, cutout, logo, background, and text animate as separate layers. At the tested desktop size, the 900 px scene occupies 1,980 px of document scroll including its pin. |
| Three-step walkthrough | GSAP ScrollTrigger holds each step for 120 viewport-height units and allocates 80 to each transition. The three holds and two transitions use 520 vh of travel. At 1440 × 900 the full pinned region is 5,580 px tall. |
| Second film and benefits | The second film scales with scroll. Desktop pins the benefit sequence and transitions between its images and headings. Mobile lays out the benefit items vertically. |
| News, statistics, and footer | The published components drive their reveals, counters, card interactions, and app-download dialog. Lenis connects scrolling to the GSAP ticker, and the included styles and scripts retain their responsive and reduced-motion branches. |

### Edit the drone flight

The server loads the actual homepage pose data from [home-flight.json](motion/home-flight.json) on page load. Select a scene in `droneJourneyScenes`, edit the relevant `keyframes`, `tabletKeyframes`, or `mobileKeyframes`, and reload the homepage. Each `at` value is normalized scene progress. Each `pose` contains the model transform. The `clips` entries start, pause, or end named actions in the model.

The original compiled [home journey component](site/_next/static/immutable/chunks/2i2l-exe3lb1x.js) and [homepage section components](site/_next/static/immutable/chunks/18suf4el0vjwg.js) are included for inspection.

## Project layout

| Location | Contents |
| --- | --- |
| [site](site/) | Page HTML, original production bundles, fonts, films, imagery, and 3D resources. |
| [data](data/) | React Flight responses for client navigation, captured content for listings and search, and browser-specific media renditions. |
| [serve.py](serve.py) | Local routing, media byte ranges, response headers, and asset URL resolution. |
| [runtime.js](runtime.js) | Local content queries, publication-date formatting, and form handoffs. |

Navigation, search, pagination, role descriptions, video playback, and 3D scrolling use the captured content. The privacy panel stores choices in the preview browser. Sending an inquiry, submitting a job application, and downloading the delivery app use the official online services.

## Watflight branding

The preview applies the Watflight wordmark across page layouts, the story player, the embedded job details, and the animated logo masks. The browser icons, default sharing card, and press-kit logo preview use the same artwork. The website still displays the captured editorial and product media, which can show Zipline branding inside the original footage, photos, and 3D model.

The vector paths in [branding-paths.json](data/branding-paths.json) are derived from the approved Watflight lockup. The server applies the same paths to the captured HTML and client bundles so the brand stays consistent during navigation and while the menu animates.
