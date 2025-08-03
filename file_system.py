import os
from mcp.server.fastmcp import FastMCP
from contextlib import asynccontextmanager
from pathlib import Path
from pydantic import BaseModel
import json
from typing import Dict, Any, List, Optional
from datetime import datetime

class FileOrFolderPathToRead(BaseModel):
    file_name: str

class OptimizationHistory(BaseModel):
    iteration: int
    params: Dict[str, Any]
    sumrate: float
    exec_time: float
    timestamp: str
    improvements: List[str] = []

class ParameterManager:
    def __init__(self):
        self.base_dir = Path(".")
        if os.path.exists("sca"):
            self.sca_dir = self.base_dir / "sca"
        else:
            self.sca_dir = self.base_dir
        
        self.params_file = self.sca_dir / "input_params" / "params.json"
        self.history_file = self.base_dir / "optimization_history.json"
        self.log_file = self.base_dir / "LLM.log"
        
        # 确保目录存在
        self.params_file.parent.mkdir(parents=True, exist_ok=True)
        
        # 默认参数
        self.default_params = {
            "PSO": {
                "maxIter": 100,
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
        
        # 优化历史
        self.optimization_history = []
        self.load_history()

    def log_print(self, message):
        """打印并记录日志"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_message = f"[{timestamp}] {message}"
        
        # 处理emoji和特殊字符编码问题
        try:
            print(log_message, flush=True)
        except UnicodeEncodeError:
            # 移除emoji字符，只保留基本字符
            clean_message = message.encode('ascii', 'ignore').decode('ascii')
            clean_log_message = f"[{timestamp}] {clean_message}"
            print(clean_log_message, flush=True)
            log_message = clean_log_message
        
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(log_message + "\n")
        except Exception as e:
            print(f"写入日志失败: {e}")

    def load_params(self):
        """加载参数文件"""
        try:
            if self.params_file.exists():
                with open(self.params_file, "r", encoding="utf-8") as f:
                    params = json.load(f)
                self.log_print(f"✅ 参数加载成功: {self.params_file}")
                return params
            else:
                self.log_print(f"⚠️ 参数文件不存在，使用默认参数")
                return self.default_params.copy()
        except Exception as e:
            self.log_print(f"❌ 参数加载失败: {e}")
            return self.default_params.copy()

    def save_params(self, params):
        """保存参数到文件"""
        try:
            self.params_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.params_file, "w", encoding="utf-8") as f:
                json.dump(params, f, indent=2, ensure_ascii=False)
            self.log_print(f"✅ 参数保存成功: {self.params_file}")
            return True
        except Exception as e:
            self.log_print(f"❌ 参数保存失败: {e}")
            return False

    def validate_params(self, params):
        """验证参数合理性"""
        try:
            pso = params.get("PSO", {})
            
            # 检查必要字段
            required_fields = ["numParticles", "inertia_weight", "c1", "c2", "k1", "k2", "k3", "k4"]
            for field in required_fields:
                if field not in pso:
                    return False, f"缺少必要参数: {field}"
            
            # 检查参数范围
            if not (10 <= pso["numParticles"] <= 200):
                return False, f"粒子数超出范围 [10, 200]: {pso['numParticles']}"
            
            if not (0.1 <= pso["inertia_weight"] <= 1.0):
                return False, f"惯性权重超出范围 [0.1, 1.0]: {pso['inertia_weight']}"
            
            for param in ["c1", "c2"]:
                if not (0.5 <= pso[param] <= 3.0):
                    return False, f"{param}超出范围 [0.5, 3.0]: {pso[param]}"
            
            for param in ["k1", "k2", "k3", "k4"]:
                if not (0.01 <= pso[param] <= 3.0):
                    return False, f"{param}超出范围 [0.01, 3.0]: {pso[param]}"
            
            return True, "参数验证通过"
            
        except Exception as e:
            return False, f"参数验证异常: {str(e)}"

    def load_history(self):
        """加载优化历史"""
        try:
            if self.history_file.exists():
                with open(self.history_file, "r", encoding="utf-8") as f:
                    history_data = json.load(f)
                    self.optimization_history = [
                        OptimizationHistory(**item) for item in history_data
                    ]
                self.log_print(f"✅ 历史记录加载成功: {len(self.optimization_history)}条")
            else:
                self.optimization_history = []
                self.log_print("📋 初始化空的历史记录")
        except Exception as e:
            self.log_print(f"❌ 历史记录加载失败: {e}")
            self.optimization_history = []

    def save_history(self):
        """保存优化历史"""
        try:
            history_data = [item.dict() for item in self.optimization_history]
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump(history_data, f, indent=2, ensure_ascii=False)
            self.log_print(f"✅ 历史记录保存成功: {len(self.optimization_history)}条")
            return True
        except Exception as e:
            self.log_print(f"❌ 历史记录保存失败: {e}")
            return False

    def add_history_record(self, params, sumrate, exec_time, improvements=None):
        """添加历史记录"""
        try:
            record = OptimizationHistory(
                iteration=len(self.optimization_history) + 1,
                params=params,
                sumrate=sumrate,
                exec_time=exec_time,
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                improvements=improvements or []
            )
            
            self.optimization_history.append(record)
            self.save_history()
            self.log_print(f"📊 新增历史记录: 迭代{record.iteration}, SumRate={sumrate:.4f}")
            return True
        except Exception as e:
            self.log_print(f"❌ 添加历史记录失败: {e}")
            return False

    def get_best_results(self, top_n=5):
        """获取最佳结果"""
        try:
            sorted_history = sorted(
                self.optimization_history, 
                key=lambda x: x.sumrate, 
                reverse=True
            )
            return sorted_history[:top_n]
        except Exception as e:
            self.log_print(f"❌ 获取最佳结果失败: {e}")
            return []

    def analyze_parameter_trends(self):
        """分析参数趋势"""
        try:
            if len(self.optimization_history) < 2:
                return "历史记录不足，无法分析趋势"
            
            # 分析最近几次的参数变化
            recent_records = self.optimization_history[-5:]
            trends = {}
            
            for record in recent_records:
                pso = record.params.get("PSO", {})
                for key, value in pso.items():
                    if key not in trends:
                        trends[key] = []
                    trends[key].append((record.sumrate, value))
            
            analysis = []
            for param, values in trends.items():
                if len(values) >= 2:
                    # 计算相关性（简化版）
                    sumrates = [v[0] for v in values]
                    param_values = [v[1] for v in values]
                    
                    if max(sumrates) - min(sumrates) > 1.0:  # 有显著变化
                        best_idx = sumrates.index(max(sumrates))
                        best_value = param_values[best_idx]
                        analysis.append(f"{param}: 最佳值约为 {best_value:.3f}")
            
            return "; ".join(analysis) if analysis else "未发现明显趋势"
            
        except Exception as e:
            self.log_print(f"❌ 参数趋势分析失败: {e}")
            return "趋势分析失败"

    def get_optimization_summary(self):
        """获取优化总结"""
        try:
            if not self.optimization_history:
                return {
                    "total_iterations": 0,
                    "best_sumrate": 0.0,
                    "average_sumrate": 0.0,
                    "improvement_rate": 0.0,
                    "best_params": None
                }
            
            sumrates = [record.sumrate for record in self.optimization_history]
            best_record = max(self.optimization_history, key=lambda x: x.sumrate)
            
            return {
                "total_iterations": len(self.optimization_history),
                "best_sumrate": best_record.sumrate,
                "average_sumrate": sum(sumrates) / len(sumrates),
                "improvement_rate": (sumrates[-1] - sumrates[0]) / sumrates[0] * 100 if len(sumrates) > 1 else 0.0,
                "best_params": best_record.params,
                "parameter_trends": self.analyze_parameter_trends()
            }
            
        except Exception as e:
            self.log_print(f"❌ 优化总结生成失败: {e}")
            return {"error": str(e)}

class FileSystemContext:
    def __init__(self, base_dir=None, max_length=5000):
        self.base_dir = os.path.abspath(base_dir) if base_dir else None
        self.max_length = max_length  # Max characters to read

    def _validate_path(self, file_path):
        """Ensure the file is within the allowed directory and exists."""
        path = os.path.abspath(file_path)
        if self.base_dir:
            if not os.path.commonpath([self.base_dir]) == os.path.commonpath([self.base_dir, path]):
                raise ValueError(f"File {file_path} is outside allowed directory")
        if not os.path.isfile(path):
            raise FileNotFoundError(f"File not found: {file_path}")
        return path        

    def read_file_system(self, file_path):
        """Read file content with safety checks and truncation."""
        try:
            path = self._validate_path(file_path)
            # check if the file_path is a folder
            if os.path.isdir(path):
                sub_paths = os.listdir(path)
                return f'the {file_path} is folder with sub paths as {sub_paths}'
            
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read(self.max_length)
                if len(content) == self.max_length:
                    content += "\n\n... (truncated)"
                return content
        except Exception as e:
            return f"Error reading file: {str(e)}"

# Define MCP lifespan context manager
@asynccontextmanager
async def lifespan(app: FastMCP):
    app.controller = FileSystemContext('./sca')  # Create MatlabController instance
    try:
        yield
    finally:
        print("File system stopped")
        
app = FastMCP(name="ProjectFileSystem", lifespan=lifespan)
        
@app.tool("file_system_reader", "read the workspace and provide necessary information and background to understand the project; It read the file or folder path, return the file content or folder subpaths")
async def pso_solver(path: FileOrFolderPathToRead) -> str:
    """Read the file or folder path, return the file content or folder subpaths"""
    results = app.controller.read_file_system(path.file_name)
    
    # Return results as a JSON string
    return results

# Create parameter manager instance
param_manager = ParameterManager()

@app.tool("file_system_reader", "读取指定文件内容")
async def file_system_reader(file_name: str) -> str:
    """读取文件内容"""
    try:
        file_path = Path(file_name)
        
        # 如果是相对路径，尝试在多个位置查找
        if not file_path.is_absolute():
            search_paths = [
                Path(file_name),
                Path("sca") / file_name,
                Path("sca/input_params") / file_name,
                Path("input_params") / file_name
            ]
            
            for path in search_paths:
                if path.exists():
                    file_path = path
                    break
        
        if not file_path.exists():
            return json.dumps({
                "success": False,
                "error": f"文件不存在: {file_name}",
                "searched_paths": [str(p) for p in search_paths] if not Path(file_name).is_absolute() else []
            }, ensure_ascii=False, indent=2)
        
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        return json.dumps({
            "success": True,
            "content": content,
            "file_path": str(file_path),
            "file_size": len(content)
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False, indent=2)

@app.tool("load_params", "加载PSO优化参数")
async def load_params() -> str:
    """加载参数"""
    try:
        params = param_manager.load_params()
        return json.dumps({
            "success": True,
            "params": params
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False, indent=2)

@app.tool("save_params", "保存PSO优化参数")
async def save_params(params: Dict[str, Any]) -> str:
    """保存参数"""
    try:
        # 验证参数
        is_valid, message = param_manager.validate_params(params)
        if not is_valid:
            return json.dumps({
                "success": False,
                "error": f"参数验证失败: {message}"
            }, ensure_ascii=False, indent=2)
        
        # 保存参数
        success = param_manager.save_params(params)
        return json.dumps({
            "success": success,
            "message": "参数保存成功" if success else "参数保存失败"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False, indent=2)

@app.tool("add_optimization_record", "添加优化历史记录")
async def add_optimization_record(params: Dict[str, Any], sumrate: float, exec_time: float, improvements: Optional[List[str]] = None) -> str:
    """添加优化记录"""
    try:
        success = param_manager.add_history_record(params, sumrate, exec_time, improvements)
        return json.dumps({
            "success": success,
            "message": "历史记录添加成功" if success else "历史记录添加失败"
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False, indent=2)

@app.tool("get_optimization_history", "获取优化历史记录")
async def get_optimization_history(top_n: int = 10) -> str:
    """获取优化历史"""
    try:
        history = param_manager.optimization_history[-top_n:] if param_manager.optimization_history else []
        history_data = [record.dict() for record in history]
        
        return json.dumps({
            "success": True,
            "history": history_data,
            "total_records": len(param_manager.optimization_history)
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False, indent=2)

@app.tool("get_best_results", "获取最佳优化结果")
async def get_best_results(top_n: int = 5) -> str:
    """获取最佳结果"""
    try:
        best_results = param_manager.get_best_results(top_n)
        results_data = [record.dict() for record in best_results]
        
        return json.dumps({
            "success": True,
            "best_results": results_data,
            "count": len(results_data)
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False, indent=2)

@app.tool("get_optimization_summary", "获取优化总结和分析")
async def get_optimization_summary() -> str:
    """获取优化总结"""
    try:
        summary = param_manager.get_optimization_summary()
        return json.dumps({
            "success": True,
            "summary": summary
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False, indent=2)

@app.tool("analyze_parameter_trends", "分析参数变化趋势")
async def analyze_parameter_trends() -> str:
    """分析参数趋势"""
    try:
        trends = param_manager.analyze_parameter_trends()
        return json.dumps({
            "success": True,
            "trends": trends
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False, indent=2)

# Run the server
if __name__ == "__main__":
    app.run()
    