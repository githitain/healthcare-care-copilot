"""
Fine-tune DistilBERT for specialty classification.

Usage (optional):
  python -m healthcare_care_copilot.training.specialty.train_distilbert --data data/training/specialty_labeled.csv
"""

from healthcare_care_copilot.core.settings import get_settings


def main():
    settings = get_settings()
    print("Training stub — implement with transformers.Trainer and datasets library.")
    print(f"HF home: {settings.hf_home}")


if __name__ == "__main__":
    main()