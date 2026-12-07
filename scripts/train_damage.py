"""Fine-tune an EfficientNet-B0 damage classifier on region crops.

Data layout (torchvision ImageFolder): DIR/train/<class>/*.jpg and DIR/val/<class>/*.jpg, where <class> is one of
config.DAMAGE_TYPES or 'benign'. Writes OUT/damage.pt and OUT/classes.json (used by `roomcheck inspect --damage-weights`).

Usage: python scripts/train_damage.py --data data/damage --out models --epochs 30
Requires: pip install -e 'vision[ml]'
"""
import argparse
import json
from pathlib import Path

import timm
import torch
from torchvision import datasets, transforms


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", default="models")
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--lr", type=float, default=3e-4)
    args = ap.parse_args()

    norm = transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
    train_tf = transforms.Compose([transforms.RandomResizedCrop(224, scale=(0.6, 1.0)), transforms.RandomHorizontalFlip(),
                                   transforms.ColorJitter(0.3, 0.3, 0.2), transforms.ToTensor(), norm])
    val_tf = transforms.Compose([transforms.Resize((224, 224)), transforms.ToTensor(), norm])
    train = datasets.ImageFolder(Path(args.data) / "train", train_tf)
    val = datasets.ImageFolder(Path(args.data) / "val", val_tf)
    dl = torch.utils.data.DataLoader(train, batch_size=32, shuffle=True, num_workers=4)
    vl = torch.utils.data.DataLoader(val, batch_size=64, num_workers=4)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = timm.create_model("efficientnet_b0", pretrained=True, num_classes=len(train.classes)).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr)
    loss_fn = torch.nn.CrossEntropyLoss()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    best = 0.0
    for epoch in range(args.epochs):
        model.train()
        for x, y in dl:
            opt.zero_grad()
            loss_fn(model(x.to(device)), y.to(device)).backward()
            opt.step()
        model.eval()
        correct = total = 0
        with torch.no_grad():
            for x, y in vl:
                correct += (model(x.to(device)).argmax(1).cpu() == y).sum().item()
                total += len(y)
        acc = correct / max(1, total)
        print(f"epoch {epoch + 1}: val acc {acc:.3f}")
        if acc >= best:
            best = acc
            torch.save(model.state_dict(), out / "damage.pt")
            (out / "classes.json").write_text(json.dumps(train.classes))
    print(f"best val acc {best:.3f}; saved {out / 'damage.pt'}")


if __name__ == "__main__":
    main()
