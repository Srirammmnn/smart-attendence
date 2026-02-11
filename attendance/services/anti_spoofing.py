try:
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    TORCH_AVAILABLE = True
except ImportError:
    print("⚠️  PyTorch not installed. Anti-spoofing will use fallback mode.", file=sys.stderr)
    TORCH_AVAILABLE = False
    torch = None
    nn = None
    
import numpy as np
import cv2
import os
import sys
from django.conf import settings

# MiniFASNet Architecture (Lightweight & Effective)
if TORCH_AVAILABLE:
    class MiniFASNet(nn.Module):
        def __init__(self, embedding_size=128, conv6_kernel=(7, 7)):
            super(MiniFASNet, self).__init__()
            self.conv1 = nn.Conv2d(3, 32, kernel_size=3, stride=2, padding=1, bias=False)
            self.bn1 = nn.BatchNorm2d(32)
            self.relu = nn.PReLU(32)

            self.conv2 = nn.Conv2d(32, 64, kernel_size=3, stride=1, padding=1, bias=False)
            self.bn2 = nn.BatchNorm2d(64)
            
            # Depthwise Separable Convolutions blocks would go here
            # Simplified for demonstration of a strong CNN backbone (ResNet-like)
            self.features = nn.Sequential(
                self._make_layer(32, 64, 2),
                self._make_layer(64, 128, 2),
                self._make_layer(128, 256, 2),
                self._make_layer(256, 512, 2),
            )
            
            self.global_pool = nn.AdaptiveAvgPool2d((1, 1))
            self.fc = nn.Linear(512, 128) # Embedding
            self.classifier = nn.Linear(128, 3) # Real, Spoof_Type_1, Spoof_Type_2

        def _make_layer(self, in_c, out_c, stride):
            return nn.Sequential(
                nn.Conv2d(in_c, out_c, 3, stride, 1, bias=False),
                nn.BatchNorm2d(out_c),
                nn.PReLU(out_c)
            )

        def forward(self, x):
            x = self.relu(self.bn1(self.conv1(x)))
            x = self.features(x)
            x = self.global_pool(x)
            x = x.flatten(1)
            embed = self.fc(x)
            prob = F.softmax(self.classifier(embed), dim=1)
            return prob, embed
else:
    MiniFASNet = None

class AntiSpoofingSystem:
    def __init__(self):
        if TORCH_AVAILABLE:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            self.model = MiniFASNet()
            self.model.to(self.device).eval()
        else:
            self.device = None
            self.model = None
            
        self.is_loaded = False
        
        # In a real production system, you would download the weights
        # self.model_path = os.path.join(settings.BASE_DIR, 'weights', 'minifasnet.pth')
        # if os.path.exists(self.model_path):
        #     self.model.load_state_dict(torch.load(self.model_path, map_location=self.device))
        #     self.is_loaded = True
        
        # For this implementation without external weights, we act as a placeholder
        # that will be replaced by the behavioral liveness checks if weights aren't present.
        print(f"Anti-Spoofing Model initialized on {self.device}", file=sys.stderr)

    def predict(self, face_roi):
        """
        Analyze face texture for spoofing traces.
        Returns: score (0.0 to 1.0, where 1.0 is Real)
        """
        # If no weights are loaded, we can't do deep learning inference. 
        # In a real deployment, the USER must download '2.7_80x80_MiniFASNetV2.pth'
        if not self.is_loaded:
            # Fallback to Laplacian heuristic if DL model not present
            gray = cv2.cvtColor(face_roi, cv2.COLOR_BGR2GRAY)
            return cv2.Laplacian(gray, cv2.CV_64F).var() / 1000.0 # Normalized heuristic

        try:
            # Preprocess
            img = cv2.resize(face_roi, (80, 80))
            img = img.astype(np.float32) / 255.0
            img = torch.from_numpy(img).permute(2, 0, 1).unsqueeze(0).to(self.device)
            
            with torch.no_grad():
                probs, _ = self.model(img)
                score = probs[0][0].item() # Probability of Class 0 (Real)
                
            return score
        except Exception as e:
            print(f"Anti-Spoof Error: {e}")
            return 0.0

