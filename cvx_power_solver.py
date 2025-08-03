from mcp.server.fastmcp import FastMCP
# import anyio
# import matlab.engine
from contextlib import asynccontextmanager
import json
import subprocess
import scipy.io
from pathlib import Path
import re
import sys
import time
import threading
from datetime import datetime

from pydantic import BaseModel


class PSOConfig(BaseModel):
    n_particles: int
    max_iter: int
    inertia: float
    c1: float
    c2: float


class OptimizationParams(BaseModel):
    numParticles: int
    maxIter: int = 100
    inertia_weight: float
    c1: float
    c2: float
    k1: float = 0.12
    k2: float = 0.63
    k3: float = 0.2
    k4: float = 0.05


class MatlabResult(BaseModel):
    success: bool = False
    sumrate: float = 0.0
    exec_time: float = 0.0
    matlab_output: str = ""
    error_msg: str = ""


# Define the MatlabController
class MatlabController:
    def __init__(self):
        self.matlab_dir = Path("sca")  # 使用相对路径
        self.matlab_exe = self._find_matlab_executable()
        self.output_dir = self.matlab_dir / "output_results"
        self.output_dir.mkdir(exist_ok=True)
        self.data_file = self.matlab_dir / "20250523.mat"
        self.params = {
            "PSO": {
                "numParticles": 80,
                "maxIter": 50,
                "inertia_weight": 0.6,
                "c1": 1.8,
                "c2": 1.8,
            }
        }

    def _find_matlab_executable(self):
        """自动查找MATLAB可执行文件"""
        possible_paths = [
            Path(r"E:\Program_Files\MATLAB2024B\Matlab2024b\bin\matlab.exe"),
            Path(r"C:\Program Files\MATLAB\R2024b\bin\matlab.exe"),
            Path(r"C:\Program Files\MATLAB\R2023b\bin\matlab.exe"),
            Path(r"C:\Program Files\MATLAB\R2022b\bin\matlab.exe"),
            Path("matlab"),  # 如果MATLAB在PATH中
        ]

        for path in possible_paths:
            if path.exists() or path.name == "matlab":
                print(f"找到MATLAB: {path}")
                return path

        # 如果都找不到，返回默认路径
        print("警告: 未找到MATLAB，使用默认路径")
        return Path(r"E:\Program_Files\MATLAB2024B\Matlab2024b\bin\matlab.exe")

    def validate_files(self):
        if not self.data_file.exists():
            raise FileNotFoundError(f"数据文件 {self.data_file} 不存在！")
        return True

    def modify_pso_params(self, config: PSOConfig):
        # Modify the PSO parameters based on the input config
        self.params["PSO"]["numParticles"] = config.n_particles
        self.params["PSO"]["maxIter"] = config.max_iter
        self.params["PSO"]["inertia_weight"] = config.inertia
        self.params["PSO"]["c1"] = config.c1
        self.params["PSO"]["c2"] = config.c2

        config_path = self.matlab_dir / "input_params" / "params.json"
        with open(config_path, "w") as f:
            json.dump(self.params, f, indent=2)

    def save_optimization_params(self, params: OptimizationParams):
        """保存优化参数到JSON文件"""
        config = {
            "PSO": {
                "numParticles": params.numParticles,
                "maxIter": params.maxIter,
                "inertia_weight": params.inertia_weight,
                "c1": params.c1,
                "c2": params.c2,
                "k1": params.k1,
                "k2": params.k2,
                "k3": params.k3,
                "k4": params.k4
            }
        }

        config_path = self.matlab_dir / "input_params" / "params.json"
        with open(config_path, "w") as f:
            json.dump(config, f, indent=2)

        return True

    def run_mainexample_matlab(self):
        """运行MainExample.m并实时显示输出，包含超时控制"""
        print("🚀 启动MATLAB进程运行MainExample...")
        start_time = time.time()

        cmd = f"""
        cd('{self.matlab_dir.as_posix()}');
        addpath(genpath('{self.matlab_dir.as_posix()}'));

        try
            fprintf('=== 开始运行MainExample.m ===\\n');
            MainExample;
            fprintf('=== MainExample.m执行完成 ===\\n');
        catch ME
            fprintf('MainExample.m执行出错: %s\\n', getReport(ME));
            rethrow(ME);
        end
        """

        result = MatlabResult()

        try:
            # 设置超时时间为15分钟（900秒）
            timeout = 900

            process = subprocess.Popen(
                [str(self.matlab_exe), "-batch", cmd],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                cwd=str(self.matlab_dir),
                bufsize=1,
                universal_newlines=True
            )

            # 实时读取输出的线程
            output_lines = []

            def read_output():
                while True:
                    try:
                        line = process.stdout.readline()
                        if not line:
                            break
                        line = line.rstrip()
                        if line:
                            output_lines.append(line)
                            # 实时显示到控制台
                            current_time = time.time() - start_time
                            print(f"[{current_time:.1f}s] {line}", flush=True)
                    except:
                        break

            # 启动输出读取线程
            output_thread = threading.Thread(target=read_output)
            output_thread.daemon = True
            output_thread.start()

            # 进度显示线程
            def show_progress():
                while process.poll() is None:
                    current_time = time.time() - start_time
                    if current_time > 30 and current_time % 30 < 1:  # 每30秒显示一次进度
                        print(f"⏱️ MATLAB运行中... 已用时: {current_time:.0f}秒", flush=True)
                    time.sleep(1)

            progress_thread = threading.Thread(target=show_progress)
            progress_thread.daemon = True
            progress_thread.start()

            # 等待进程完成或超时
            try:
                return_code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                print(f"❌ MATLAB执行超时（{timeout}秒），强制终止进程")
                process.kill()
                result.error_msg = f"MATLAB执行超时（{timeout}秒）"
                return result

            # 等待输出线程完成
            output_thread.join(timeout=5)

            # 读取stderr
            stderr_output = process.stderr.read()

            # 合并所有输出
            all_output = "\n".join(output_lines)
            if stderr_output:
                all_output += "\n" + stderr_output
                print(f"MATLAB错误输出: {stderr_output}", flush=True)

            result.matlab_output = all_output
            result.exec_time = time.time() - start_time

            if return_code == 0:
                # 提取sumrate
                result.sumrate = self.extract_sumrate_enhanced(all_output)
                result.success = True
                print(f"✅ MATLAB执行成功! 用时: {result.exec_time:.1f}秒, SumRate: {result.sumrate:.4f}")
            else:
                result.error_msg = f"MATLAB执行失败，返回码: {return_code}"
                print(f"❌ {result.error_msg}")

        except Exception as e:
            result.error_msg = f"MATLAB执行异常: {str(e)}"
            result.exec_time = time.time() - start_time
            print(f"❌ {result.error_msg}")

        return result

    def run_matlab(self):
        cmd = f"""
        cd('{self.matlab_dir.as_posix()}');
        addpath(genpath('{self.matlab_dir.as_posix()}'));

        try
            PSO_Test
        catch ME
            disp(getReport(ME));
        end
        """  # Replace with your MATLAB script

        process = subprocess.Popen(
            [str(self.matlab_exe), "-batch", cmd],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=str(self.matlab_dir)
        )

        terminal_results = ''

        while True:
            line = process.stdout.readline()
            if not line and process.poll() is not None:
                break
            if line:
                terminal_results += line
                print(line.strip())
        return terminal_results

    def run_mainexample(self):
        """运行MainExample.m并实时显示输出"""
        cmd = f"""
        cd('{self.matlab_dir.as_posix()}');
        addpath(genpath('{self.matlab_dir.as_posix()}'));

        try
            fprintf('=== 开始运行MainExample.m ===\\n');
            MainExample;
            fprintf('=== MainExample.m执行完成 ===\\n');
        catch ME
            fprintf('MainExample.m执行出错: %s\\n', getReport(ME));
        end
        """

        process = subprocess.Popen(
            [str(self.matlab_exe), "-batch", cmd],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=str(self.matlab_dir),
            bufsize=1,  # 行缓冲
            universal_newlines=True
        )

        terminal_results = ''

        # 实时读取并显示输出
        while True:
            line = process.stdout.readline()
            if not line and process.poll() is not None:
                break
            if line:
                terminal_results += line
                # 实时显示到控制台
                print(line.rstrip(), flush=True)
                sys.stdout.flush()

        # 等待进程完成
        process.wait()

        # 读取stderr中的错误信息
        stderr_output = process.stderr.read()
        if stderr_output:
            terminal_results += "\n" + stderr_output
            print(f"MATLAB错误输出: {stderr_output}", flush=True)

        return terminal_results

    def extract_sumrate_enhanced(self, matlab_output):
        """增强的sumrate提取方法，支持多种格式和文件读取"""
        try:
            # 首先尝试从MATLAB输出中提取
            sumrate_from_output = self.extract_sumrate(matlab_output)
            if sumrate_from_output > 0:
                return sumrate_from_output

            # 然后尝试从结果文件中读取
            result_file = self.matlab_dir / "output_results" / "latest_result.json"
            if result_file.exists():
                try:
                    with open(result_file, 'r') as f:
                        result_data = json.load(f)
                        if 'sumrate' in result_data:
                            print(f"📁 从结果文件读取到sumrate: {result_data['sumrate']}")
                            return float(result_data['sumrate'])
                except:
                    pass

            # 最后使用默认值
            print("⚠️ 未能提取到有效的sumrate值，使用默认值0.0")
            return 0.0

        except Exception as e:
            print(f"❌ sumrate提取失败: {e}")
            return 0.0

    def extract_sumrate(self, matlab_output):
        """从MATLAB输出中提取sumrate数值"""
        try:
            # 查找不同格式的sumrate输出模式
            patterns = [
                r'FinalSumRate:\s*([\d\.]+)',  # 新增的标准格式
                r'sumrate\s*=\s*([\d\.]+)',  # 基本的 "sumrate = 数值"
                r'Q_sumrate\s*=\s*([\d\.]+)',  # "Q_sumrate = 数值"
                r'P_sumrate\s*=\s*([\d\.]+)',  # "P_sumrate = 数值"
                r'gBestScore_sumrate\s*=\s*([\d\.]+)',  # "gBestScore_sumrate = 数值"
                r'最终sumrate:\s*([\d\.]+)',  # 中文格式
                r'Final sumrate:\s*([\d\.]+)',  # 英文格式
                r'Best Score.*?sumrate\s*=\s*([\d\.]+)',  # 从迭代输出中提取
            ]

            sumrate_values = []

            for pattern in patterns:
                matches = re.findall(pattern, matlab_output, re.DOTALL | re.IGNORECASE)
                if matches:
                    # 将所有匹配的数值转换为float并添加到列表
                    for match in matches:
                        try:
                            sumrate_values.append(float(match))
                        except ValueError:
                            continue

            if sumrate_values:
                # 返回最大的sumrate数值（通常是最佳结果）
                best_sumrate = max(sumrate_values)
                print(f"📊 从MATLAB输出提取到sumrate: {best_sumrate}")
                return best_sumrate
            else:
                print("⚠️ 在MATLAB输出中未找到sumrate值")
                return 0.0

        except Exception as e:
            print(f"❌ 提取sumrate时出错: {e}")
            return 0.0


# Define MCP lifespan context manager
@asynccontextmanager
async def lifespan(app: FastMCP):
    app.controller = MatlabController()  # Create MatlabController instance
    print("MATLAB controller started")
    try:
        yield
    finally:
        print("MATLAB controller stopped")


# Create the FastMCP server
app = FastMCP(name="CVXPowerServer", lifespan=lifespan)


# Register the tool for CVX power solver
@app.tool("pso_solver", "Modify the PSO parameters, solve the power allocation and return the allocation results")
async def pso_solver(config: PSOConfig) -> str:
    """Solve the power allocation and return the feasibility flag"""

    # Validate files and modify parameters
    app.controller.validate_files()
    app.controller.modify_pso_params(config)

    # Run MATLAB optimization
    results = app.controller.run_matlab()

    # Return results as a JSON string
    return results


@app.tool("run_mainexample", "运行MainExample.m文件并返回包含sumrate的结果，实时显示MATLAB输出")
async def run_mainexample_tool() -> str:
    """运行MainExample.m文件并返回包含sumrate的结果"""

    try:
        print("=== 开始运行MainExample.m ===")

        # 运行MATLAB MainExample
        results = app.controller.run_mainexample()

        # 提取sumrate
        sumrate = app.controller.extract_sumrate(results)

        result_dict = {
            "matlab_output": results,
            "sumrate": sumrate,
            "status": "success" if sumrate is not None else "failed"
        }

        print(f"=== MainExample.m执行完成，sumrate: {sumrate} ===")

        return json.dumps(result_dict, ensure_ascii=False, indent=2)

    except Exception as e:
        error_result = {
            "error": str(e),
            "status": "error"
        }
        print(f"运行MainExample.m时发生错误: {str(e)}")
        return json.dumps(error_result, ensure_ascii=False, indent=2)


@app.tool("save_optimization_params", "保存优化参数到JSON文件")
async def save_optimization_params_tool(params: OptimizationParams) -> str:
    """保存优化参数到JSON文件"""

    try:
        success = app.controller.save_optimization_params(params)

        if success:
            print(f"参数已成功保存: numParticles={params.numParticles}, inertia_weight={params.inertia_weight}, etc.")
            return json.dumps({
                "status": "success",
                "message": "参数已成功保存",
                "params": {
                    "numParticles": params.numParticles,
                    "maxIter": params.maxIter,
                    "inertia_weight": params.inertia_weight,
                    "c1": params.c1,
                    "c2": params.c2,
                    "k1": params.k1,
                    "k2": params.k2,
                    "k3": params.k3,
                    "k4": params.k4
                }
            }, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "status": "failed",
                "message": "保存参数失败"
            }, ensure_ascii=False)

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"保存参数时发生错误: {str(e)}"
        }, ensure_ascii=False)


# Run the server
if __name__ == "__main__":
    app.run()
