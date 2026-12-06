"""Small causal temporal-convolution predictor; no future-dependent normalization."""
import torch
from torch import nn
from torch.nn import functional as F

class CausalResidualBlock(nn.Module):
    def __init__(self,channels,dilation):
        super().__init__()
        self.left_padding=2*dilation
        self.convolution=nn.Conv1d(channels,channels,3,dilation=dilation)
    def forward(self,x):
        return x+F.relu(self.convolution(F.pad(x,(self.left_padding,0))))

class TCNForecaster(nn.Module):
    """4→16 channels; causal dilations 1,2,4; four next-reading predictions."""
    def __init__(self):
        super().__init__()
        self.project=nn.Conv1d(4,16,1)
        self.blocks=nn.Sequential(*(CausalResidualBlock(16,d) for d in (1,2,4)))
        self.output=nn.Conv1d(16,4,1)
    def forward(self,x):
        hidden=F.relu(self.project(x.transpose(1,2)))
        return self.output(self.blocks(hidden)).transpose(1,2)
