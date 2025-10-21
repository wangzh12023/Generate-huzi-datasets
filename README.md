# Generate-huzi-datasets

### Description
This repository contains scripts to generate Huzi dialogue datasets from raw markdown files. The datasets are cleaned and processed to be suitable for training dialogue models.

### How to use

1. revise parameters in `configs_.py`

2. run `clean_data.py` to clean raw markdown files and generate processed dataset in `processed_dataset/`
3. run `generate_datasets.py` to generate final dataset in `final_dataset/`
