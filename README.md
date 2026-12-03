# 1¢ Devices Tutorial

This is a tutorial for building 1¢ devices. The paper is published in [ACM TEI 2027](https://tei.acm.org/2027/) titled "1¢ Devices: Implementing Ultra-Low-Cost Disposable and Consumable Interactive Devices using Backscatter RF" by Daehwa Kim, Owen Weltchek, Chris Harrison, Scott E. Hudson. 
## Prototype Ideas

Create disposable/consumable smart devices with 1¢ Devices. Please see examples in our project page: [daehwakim.com/1cent](https://daehwakim.com/1cent) (TODO).

## Hardware Prerequisites
* [LiteVNA](https://www.amazon.com/LiteVNA-64-Analyzer-50KHz-6-3GHz-Portable-Vector/dp/B09T2LYY65/ref=sr_1_3_pp?crid=1J104Z0GT407N&dib=eyJ2IjoiMSJ9.eOmM0T4FT6CZrdBhfQPjKsHrC2Mn_-QMCVpE7x3Z3cpTLV8toXfTVPLXMvj26CFEDjy77ffhzyx2XxyZLC-9vxwD-w19dhYjTN9lnO25Gg0ND83OXgwSGqThFyt32R_AuJsGP6MEGdW_9Xs0NFTBj-Isd25POb7nkUm0tirwfoFPN676YUFYMFzkl4JWG5U7gcm7YH26hLLP0kJ0v4itAIfl-qYOELMZxPMS4iOhcJ4.8hINjUYcULS-2FAfzpd1jZLe0962ON6f3Rn60xwT52g&dib_tag=se&keywords=litevna&qid=1795898598&sprefix=lite+vna%2Caps%2C169&sr=8-3) sensing device.
* Receiver and transmitter reader antennas. Two configurations are possible. Basic setup needs two [vivaldi antennas](https://www.amazon.com/Broadband-Directional-Wideband-Frequency-Polarization/dp/B0BB155V6Z/ref=sims_dp_d_dex_ai_rank_model_1_d_v1_d_sccl_2_7/145-9402758-2048549?pd_rd_w=hUIhp&content-id=amzn1.sym.da0b205c-8cc7-4a8d-9d0a-8ed3705890a2&pf_rd_p=da0b205c-8cc7-4a8d-9d0a-8ed3705890a2&pf_rd_r=VV6HAHSSJ7QVR4T55SVP&pd_rd_wg=vGGFd&pd_rd_r=435c49ed-da99-4737-9bd1-97dbc368a6c8&pd_rd_i=B0BB155V6Z&psc=1).
* Materials to make antenna. There are various options. You can use [copper tape](https://www.amazon.com/Kirecoo-Conductive-Shielding-Electrical-Grounding/dp/B09Z6F9RFG/ref=sr_1_4_pp?crid=GS4RH0C3VN5J&dib=eyJ2IjoiMSJ9.XmUtSyIic8_E3Qr4oK0quFqV9fQ6eofMY8kCHCHy57CVLl_6hj4H240or6nrvG_F5MGeXxgOQ32IfN7pTvSVilsffLLvymLyJ3u59lkIGzs-IEvRoWyuul6Sdp8sxSjg38KkfsL0oKxwXx5JQcTjKtIJxK9tzjxG1bNDBRHZbtaSiazVQ5GdB7jMfj_dNWyeWvL8m_0-pCxTpZiFD23r58Z2R4oDJae0jv8BaAvmBO4.C_VmhGYqq8iNyfPMhpU26ka07TNt4hgVc28SYbKxdWw&dib_tag=se&keywords=copper+tape&qid=1795898780&sprefix=copper+tap%2Caps%2C181&sr=8-4), [gold leaf](amazon.com/gp/aw/d/B0FGQ88BGC?pd_rd_plhdr=t&hsa_cr_id=0&qid=1795898825&sr=1-2-fec03104-6f11-4242-8f79-15fae2896f66&i=aps&aref=CtXJDQxccl&_encoding=UTF8&ref_=sbx_s_sparkle_sbtcd_asin_1_title&pd_rd_w=FDSMP&content-id=amzn1.sym.22e060df-ce87-467b-805a-61b8bd37fbe9%3Aamzn1.sym.22e060df-ce87-467b-805a-61b8bd37fbe9&pf_rd_p=22e060df-ce87-467b-805a-61b8bd37fbe9&pf_rd_r=T75RYDHZ66FAZAHMHJKJ&pd_rd_wg=HbubG&pd_rd_r=ec409176-d0ec-4d66-9f16-80981478575f), silver nanoparticle ink/pen, etc. Substrate can be paper, plastic, or any other non-conductive materials.
* Some [SMA cables](https://www.amazon.com/XRDS-RF-Coaxial-Extension-Antenna/dp/B0C4TGKFQ3/ref=sr_1_1_sspa?crid=D97P0ZFXWJQQ&dib=eyJ2IjoiMSJ9.OUWi8J75P2XTLHU3GK3LDavnqWJWBx2uVaXCMKiEF2QMKqVBxDZTiBzE6cFeyTju3qaOjyDCFaNcH7_uZ1yefyqGrroFhQnx4EVSL6sOTSDscJU09uxceHDlc7KpFWiMu79iJmCvYukdCNfII9Esynq_EDS1EU-YJSgxdxTZYnG1ih8L3VghwAnths-NhwQbPOqL5OqW9Gguhw2B76k_V5VxzSjYO8yUmQRjbcFz1NI.gz5Ed4EPRbpkXqolqTtezdx7xZFLFHo7lDWHMnUj_2k&dib_tag=se&keywords=sma%2Bcable&qid=1761670788&sprefix=sma%2Bcabl%2Caps%2C136&sr=8-1-spons&sp_csd=d2lkZ2V0TmFtZT1zcF9hdGY&th=1).
* Vinyl cutter is useful to make antenna traces. We used [Roland Vinyl Cutter](https://www.rolanddga.com/support/products/cutting/camm-1-gx-24-24-vinyl-cutter)

## Tag Antenna Designs
Files provided in [`antenna_design`](./antenna_design/) folder.

Three types of antenna topologies. See [`antenna_design/meander.pdf`](./antenna_design/meander.pdf), [`antenna_design/slot.pdf`](./antenna_design/slot.pdf), and [`antenna_design/spiral.pdf`](./antenna_design/spiral.pdf).

<img src="images/topology.jpeg" alt="Three types of antenna topologies" width="600">


Monopole antenna with various length. See [`antenna_design/monopole_batch`](./antenna_design/monopole_batch).

<img src="images/identification_signal.jpeg" alt="monopole" width="100%">

## Quick Start
We used python version==3.10.19. Install the dependencies via:
```
cd code/
python3.10 -m venv venv
source ./venv/bin/activate
pip install -r requirements.txt
```

Place two antennas as shown below.

<img src="images/antenna_placement.jpeg" alt="antenna placement" width="300">

Run below to see visualizer.
```
cd code/
python demo.py
```
or specify the frequency range and number of datapoints.
```
python demo.py -S 0.5e9 -E 2.5e9 -N 101
```

<img src="images/software.jpeg" alt="1 cent devices software preview" width="600">

## VNA Calibration

When you change the any cables, amplifier, multiplexer, etc, you must calibrate the VNA device to obtain optimal transmission and reliable impedance measurement. The procedure is like below:

0. Ready for the calibration kit.
There is a small zipper bag with four SMA calibration components.

1. Run calibration program
```
cd utils/
python collect_calib.py
```
2. Collect calibration data.
When you run program, you will see below:
```
Connect open and press ENTER:
```
Then, connect the `open` kit to the **Port 1** after the wires, amplifier, etc. When you press enter, it will take a few seconds to sweep the frequencies and collect data. Subsequently, you will see instructions for `short` and `match`. Connect the corresponding kit for each to the **Port 1**.

Finally, for `thru`, connect the desired wire with female-female SMA connectors throughout **Port 1** to **Port 2**.

Note, when it with multiplexer, you need to do this process repeatedly as many as the channel numbers with each channel acivated. 

3. Confirm calibration result.
The data is saved in `utils/data/`. Below code will show the calibration results.
```
python collect_calib.py
```
Here's example calibration result. (Blue: ground truth, Green: after calibration, Red: before calibration)
| Open       | Short      | Match      | Thru       |
|------------|------------|------------|------------|
| ![](images/cal_open.png) The green must be at infinite       | ![](images/cal_short.png) The green must be at zero     | ![](images/cal_match.png) The green must be at center     | Smith chart for thru is not valid       |
| ![](images/signal_open.png) The S11 magnitude (blue line) is ideally flat at 0 dB    | ![](images/signal_short.png) The S11 magnitude (blue line) is ideally flat at 0 dB     | ![](images/signal_match.png) The S11 magnitude (blue line) is ideally very large minus dB     | ![](images/signal_thru.png) The S21 magnitude (red line) is ideally very large minus dB      |

Over time the hardware may unstable (especially at high frequency), it may not be perfectly calibrated. That's fine. But if calibration result does not significantly match these images, there might be connection issue in the antennas. Check again connections and recalibrate the VNA.

4. Relocate the calibration files as desired.
Default folder is `data/`. You can change the folder name, for example, `vivaldi`.

5. Apply the calibration data.
In the function `set_calibration` in `demo.py`, default folder is `data/`. you can change the line:
```
# name = ["data"]
name = ["vivaldi"]
# name = ["data-ch1","data-ch2"]
```

If you want to use the reader configuration 2. (The one with multiplexer. See our [paper](https://daehwakim.com/paper/1c-devices_paper.pdf).) The first in the list is for channel 1, the second in the list is for channel 2, etc. Currently as default it is using multiplexer.


## Record Data

Pressing `Record` button will record the fixed amount of data points (70 frames). Pressing it again will accumulate the data frame for that selected label. It record raw signal without the signal subtraction. The recorded data will be saved in `data/` folder.

## Live Classification

There are two ways to use training data: 1) collected data on live, 2) saved data in the file (using `Load` button). Pressing `Train` button will create the extra tree classification model. It uses the current signal subtraction model to create features. Pressing `Classify` button will classify the current signal and show the result in the text field.


## Visualize Data
Run script below to see the offline signal visualizer.
```
python read_data.py
```

The recorded data is saved in `data/` folder. An example file is available in this repo. Load the file via `Load` button.

<img src="images/file_reader.jpeg" alt="file reader preview" width="600">

## Credit
[NanoVNA V2](https://github.com/nanovna-v2/NanoVNA2)