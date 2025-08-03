#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创建默认参数文件的脚本
"""
import json
import os

def create_params_file():
    # 确保目录存在
    params_dir = "sca/input_params"
    os.makedirs(params_dir, exist_ok=True)
    
    # 默认参数
    default_params = {
        "PSO": {
            "numParticles": 65,
            "inertia_weight": 0.7,
            "c1": 1.9,
            "c2": 2.1,
            "k1": 1.4,
            "k2": 1.5,
            "k3": 1.2,
            "k4": 1.0
        }
    }
    
    # 写入文件
    params_file = os.path.join(params_dir, "params.json")
    with open(params_file, "w", encoding="utf-8") as f:
        json.dump(default_params, f, indent=2, ensure_ascii=False)
    
    print(f"✅ 参数文件已创建: {params_file}")
    print(f"📋 内容:")
    print(json.dumps(default_params, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    create_params_file() 