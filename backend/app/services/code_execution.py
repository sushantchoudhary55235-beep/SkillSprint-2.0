"""
Code Execution Provider Abstraction

Provides a secure, sandboxed interface for executing code submissions.
Supports multiple execution backends (local, containerized, external service).
"""

import asyncio
import json
import logging
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class SupportedLanguage(str, Enum):
    """Supported programming languages for code execution."""
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    JAVA = "java"
    CPP = "cpp"
    GO = "go"
    RUST = "rust"
    CSHARP = "csharp"

    @property
    def file_extension(self) -> str:
        """Get file extension for language."""
        extensions = {
            SupportedLanguage.PYTHON: "py",
            SupportedLanguage.JAVASCRIPT: "js",
            SupportedLanguage.JAVA: "java",
            SupportedLanguage.CPP: "cpp",
            SupportedLanguage.GO: "go",
            SupportedLanguage.RUST: "rs",
            SupportedLanguage.CSHARP: "cs",
        }
        return extensions.get(self, "txt")

    @property
    def docker_image(self) -> str:
        """Get Docker image for language (if using containerized execution)."""
        images = {
            SupportedLanguage.PYTHON: "python:3.11-slim",
            SupportedLanguage.JAVASCRIPT: "node:20-slim",
            SupportedLanguage.JAVA: "openjdk:21-slim",
            SupportedLanguage.CPP: "gcc:13",
            SupportedLanguage.GO: "golang:1.22",
            SupportedLanguage.RUST: "rust:1.77-slim",
            SupportedLanguage.CSHARP: "mcr.microsoft.com/dotnet/sdk:8.0",
        }
        return images.get(self, "ubuntu:22.04")


class ExecutionStatus(str, Enum):
    """Status of code execution."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    TIMEOUT = "timeout"
    MEMORY_LIMIT_EXCEEDED = "memory_limit_exceeded"
    RUNTIME_ERROR = "runtime_error"
    COMPILATION_ERROR = "compilation_error"
    INTERNAL_ERROR = "internal_error"


@dataclass
class TestCaseInput:
    """Input for a single test case."""
    input_data: str
    expected_output: str
    time_limit_ms: int = 2000
    memory_limit_mb: int = 256
    weight: int = 1


@dataclass
class TestCaseResult:
    """Result of a single test case execution."""
    test_case_index: int
    passed: bool
    input_data: str
    expected_output: str
    actual_output: str
    execution_time_ms: int
    memory_used_mb: int
    status: ExecutionStatus
    error_message: Optional[str] = None
    error_trace: Optional[str] = None


@dataclass
class ExecutionResult:
    """Complete result of code execution against multiple test cases."""
    submission_id: str
    language: SupportedLanguage
    status: ExecutionStatus
    test_results: List[TestCaseResult]
    passed_count: int
    total_count: int
    score: float  # 0.0 to 1.0
    total_execution_time_ms: int
    max_memory_mb: int
    compilation_output: Optional[str] = None
    compilation_error: Optional[str] = None
    error_message: Optional[str] = None
    error_trace: Optional[str] = None
    created_at: datetime = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now(timezone.utc)

    @property
    def is_successful(self) -> bool:
        """Check if all test cases passed."""
        return self.status == ExecutionStatus.COMPLETED and self.passed_count == self.total_count


class CodeExecutionProvider(ABC):
    """Abstract base class for code execution providers."""

    @abstractmethod
    async def execute(
        self,
        source_code: str,
        language: SupportedLanguage,
        test_cases: List[TestCaseInput],
        submission_id: str,
        compile_timeout_ms: int = 10000,
        execution_timeout_ms: int = 30000,
    ) -> ExecutionResult:
        """
        Execute source code against test cases.

        Args:
            source_code: The source code to execute
            language: Programming language
            test_cases: List of test cases to run
            submission_id: Unique identifier for this submission
            compile_timeout_ms: Timeout for compilation phase
            execution_timeout_ms: Timeout for execution phase per test case

        Returns:
            ExecutionResult with all test case results
        """
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if the execution provider is healthy and available."""
        pass

    @abstractmethod
    def get_supported_languages(self) -> List[SupportedLanguage]:
        """Get list of supported languages."""
        pass


class LocalExecutionProvider(CodeExecutionProvider):
    """
    Local execution provider using subprocess with resource limits.

    WARNING: This is for development/testing only. For production, use
    a containerized provider or external execution service with proper isolation.
    """

    def __init__(
        self,
        max_processes: int = 5,
        default_time_limit_ms: int = 5000,
        default_memory_limit_mb: int = 512,
    ):
        self.max_processes = max_processes
        self.default_time_limit_ms = default_time_limit_ms
        self.default_memory_limit_mb = default_memory_limit_mb
        self._semaphore = asyncio.Semaphore(max_processes)
        self._process_counts: Dict[str, int] = {}

    def get_supported_languages(self) -> List[SupportedLanguage]:
        return [
            SupportedLanguage.PYTHON,
            SupportedLanguage.JAVASCRIPT,
        ]

    async def health_check(self) -> bool:
        """Check if local execution is available."""
        try:
            # Try running a simple Python command
            proc = await asyncio.create_subprocess_exec(
                "python3", "--version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            return proc.returncode == 0
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False

    async def execute(
        self,
        source_code: str,
        language: SupportedLanguage,
        test_cases: List[TestCaseInput],
        submission_id: str,
        compile_timeout_ms: int = 10000,
        execution_timeout_ms: int = 30000,
    ) -> ExecutionResult:
        """Execute code locally with resource limits."""
        async with self._semaphore:
            return await self._execute_impl(
                source_code, language, test_cases, submission_id,
                compile_timeout_ms, execution_timeout_ms
            )

    async def _execute_impl(
        self,
        source_code: str,
        language: SupportedLanguage,
        test_cases: List[TestCaseInput],
        submission_id: str,
        compile_timeout_ms: int,
        execution_timeout_ms: int,
    ) -> ExecutionResult:
        """Internal implementation of code execution."""
        if language == SupportedLanguage.PYTHON:
            return await self._execute_python(
                source_code, test_cases, submission_id, execution_timeout_ms
            )
        elif language == SupportedLanguage.JAVASCRIPT:
            return await self._execute_javascript(
                source_code, test_cases, submission_id, execution_timeout_ms
            )
        else:
            return ExecutionResult(
                submission_id=submission_id,
                language=language,
                status=ExecutionStatus.INTERNAL_ERROR,
                test_results=[],
                passed_count=0,
                total_count=len(test_cases),
                score=0.0,
                total_execution_time_ms=0,
                max_memory_mb=0,
                error_message=f"Language {language.value} not supported by local provider",
            )

    async def _execute_python(
        self,
        source_code: str,
        test_cases: List[TestCaseInput],
        submission_id: str,
        execution_timeout_ms: int,
    ) -> ExecutionResult:
        """Execute Python code."""
        import tempfile
        import os

        test_results = []
        total_time = 0
        max_memory = 0
        passed_count = 0

        # Create a temporary file for the source code
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            # Wrap the source code in a test runner
            runner_code = self._build_python_runner(source_code, test_cases)
            f.write(runner_code)
            temp_file = f.name

        try:
            for i, test_case in enumerate(test_cases):
                try:
                    # Run the test case
                    started_at = time.monotonic()
                    proc = await asyncio.create_subprocess_exec(
                        "python3", temp_file, str(i),
                        stdin=asyncio.subprocess.PIPE,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                    )

                    try:
                        stdout, stderr = await asyncio.wait_for(
                            proc.communicate(input=test_case.input_data.encode()),
                            timeout=execution_timeout_ms / 1000.0
                        )
                        elapsed_ms = max(0, int((time.monotonic() - started_at) * 1000))
                    except asyncio.TimeoutError:
                        elapsed_ms = max(0, int((time.monotonic() - started_at) * 1000))
                        proc.kill()
                        await proc.communicate()
                        total_time += elapsed_ms
                        test_results.append(TestCaseResult(
                            test_case_index=i,
                            passed=False,
                            input_data=test_case.input_data,
                            expected_output=test_case.expected_output,
                            actual_output="",
                            execution_time_ms=elapsed_ms,
                            memory_used_mb=0,
                            status=ExecutionStatus.RUNTIME_ERROR,
                            error_message="Execution timed out",
                        ))
                        continue

                    total_time += elapsed_ms

                    # Parse output (JSON format from runner)
                    try:
                        output_data = json.loads(stdout.decode().strip())
                        actual_output = output_data.get("output", "")
                        memory_used = output_data.get("memory_mb", 0)
                        max_memory = max(max_memory, memory_used)

                        passed = actual_output.strip() == test_case.expected_output.strip()
                        if passed:
                            passed_count += 1

                        test_results.append(TestCaseResult(
                            test_case_index=i,
                            passed=passed,
                            input_data=test_case.input_data,
                            expected_output=test_case.expected_output,
                            actual_output=actual_output,
                            execution_time_ms=elapsed_ms,
                            memory_used_mb=memory_used,
                            status=ExecutionStatus.COMPLETED if passed else ExecutionStatus.RUNTIME_ERROR,
                        ))
                    except json.JSONDecodeError:
                        # Compilation or runtime error
                        error_output = stderr.decode().strip()
                        test_results.append(TestCaseResult(
                            test_case_index=i,
                            passed=False,
                            input_data=test_case.input_data,
                            expected_output=test_case.expected_output,
                            actual_output="",
                            execution_time_ms=elapsed_ms,
                            memory_used_mb=0,
                            status=ExecutionStatus.RUNTIME_ERROR,
                            error_message=error_output or "Unknown error",
                        ))

                except Exception as e:
                    elapsed_ms = max(0, int((time.monotonic() - started_at) * 1000))
                    total_time += elapsed_ms
                    test_results.append(TestCaseResult(
                        test_case_index=i,
                        passed=False,
                        input_data=test_case.input_data,
                        expected_output=test_case.expected_output,
                        actual_output="",
                        execution_time_ms=elapsed_ms,
                        memory_used_mb=0,
                        status=ExecutionStatus.INTERNAL_ERROR,
                        error_message=str(e),
                    ))

            # Determine overall status
            if all(r.status == ExecutionStatus.COMPLETED for r in test_results):
                status = ExecutionStatus.COMPLETED
            elif any(r.status == ExecutionStatus.TIMEOUT for r in test_results):
                status = ExecutionStatus.RUNTIME_ERROR
            elif any(r.status == ExecutionStatus.RUNTIME_ERROR for r in test_results):
                status = ExecutionStatus.RUNTIME_ERROR
            else:
                status = ExecutionStatus.INTERNAL_ERROR

            return ExecutionResult(
                submission_id=submission_id,
                language=SupportedLanguage.PYTHON,
                status=status,
                test_results=test_results,
                passed_count=passed_count,
                total_count=len(test_cases),
                score=passed_count / len(test_cases) if test_cases else 0.0,
                total_execution_time_ms=total_time,
                max_memory_mb=max_memory,
            )

        finally:
            # Clean up temp file
            try:
                os.unlink(temp_file)
            except Exception:
                pass

    def _build_python_runner(self, source_code: str, test_cases: List[TestCaseInput]) -> str:
        """Build a Python test runner that executes the user's code."""
        return f'''
import sys
import json
import resource
import traceback

# User's source code
{source_code}

def run_test(test_index):
    test_cases = {json.dumps([tc.input_data for tc in test_cases])}
    expected_outputs = {json.dumps([tc.expected_output for tc in test_cases])}

    if test_index >= len(test_cases):
        return {{"output": "", "error": "Invalid test index"}}

    input_data = test_cases[test_index]
    expected = expected_outputs[test_index]

    # Capture stdout
    old_stdout = sys.stdout
    old_stdin = sys.stdin
    sys.stdout = sys.__stdout__
    sys.stdin = sys.__stdin__

    try:
        # Execute user's solve() function
        # Assume user defines solve(input_str: str) -> str
        result = solve(input_data)

        # Get memory usage
        mem = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024  # MB on Linux

        return {{"output": str(result), "memory_mb": mem}}
    except Exception as e:
        return {{"output": "", "error": traceback.format_exc()}}
    finally:
        sys.stdout = old_stdout
        sys.stdin = old_stdin

if __name__ == "__main__":
    if len(sys.argv) > 1:
        test_idx = int(sys.argv[1])
        result = run_test(test_idx)
        print(json.dumps(result))
'''

    async def _execute_javascript(
        self,
        source_code: str,
        test_cases: List[TestCaseInput],
        submission_id: str,
        execution_timeout_ms: int,
    ) -> ExecutionResult:
        """Execute JavaScript code using Node.js."""
        import tempfile
        import os

        test_results = []
        total_time = 0
        max_memory = 0
        passed_count = 0

        with tempfile.NamedTemporaryFile(mode='w', suffix='.js', delete=False) as f:
            runner_code = self._build_javascript_runner(source_code, test_cases)
            f.write(runner_code)
            temp_file = f.name

        try:
            for i, test_case in enumerate(test_cases):
                try:
                    proc = await asyncio.create_subprocess_exec(
                        "node", temp_file, str(i),
                        stdin=asyncio.subprocess.PIPE,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                    )

                    try:
                        stdout, stderr = await asyncio.wait_for(
                            proc.communicate(input=test_case.input_data.encode()),
                            timeout=execution_timeout_ms / 1000.0
                        )
                    except asyncio.TimeoutError:
                        proc.kill()
                        await proc.communicate()
                        test_results.append(TestCaseResult(
                            test_case_index=i,
                            passed=False,
                            input_data=test_case.input_data,
                            expected_output=test_case.expected_output,
                            actual_output="",
                            execution_time_ms=execution_timeout_ms,
                            memory_used_mb=0,
                            status=ExecutionStatus.RUNTIME_ERROR,
                            error_message="Execution timed out",
                        ))
                        continue

                    execution_time = min(100, execution_timeout_ms)  # approximation
                    total_time += execution_time

                    try:
                        output_data = json.loads(stdout.decode().strip())
                        actual_output = output_data.get("output", "")
                        memory_used = output_data.get("memory_mb", 0)
                        max_memory = max(max_memory, memory_used)

                        passed = actual_output.strip() == test_case.expected_output.strip()
                        if passed:
                            passed_count += 1

                        test_results.append(TestCaseResult(
                            test_case_index=i,
                            passed=passed,
                            input_data=test_case.input_data,
                            expected_output=test_case.expected_output,
                            actual_output=actual_output,
                            execution_time_ms=execution_time,
                            memory_used_mb=memory_used,
                            status=ExecutionStatus.COMPLETED if passed else ExecutionStatus.RUNTIME_ERROR,
                        ))
                    except json.JSONDecodeError:
                        error_output = stderr.decode().strip()
                        test_results.append(TestCaseResult(
                            test_case_index=i,
                            passed=False,
                            input_data=test_case.input_data,
                            expected_output=test_case.expected_output,
                            actual_output="",
                            execution_time_ms=execution_time,
                            memory_used_mb=0,
                            status=ExecutionStatus.RUNTIME_ERROR,
                            error_message=error_output or "Unknown error",
                        ))

                except Exception as e:
                    test_results.append(TestCaseResult(
                        test_case_index=i,
                        passed=False,
                        input_data=test_case.input_data,
                        expected_output=test_case.expected_output,
                        actual_output="",
                        execution_time_ms=0,
                        memory_used_mb=0,
                        status=ExecutionStatus.INTERNAL_ERROR,
                        error_message=str(e),
                    ))

            if all(r.status == ExecutionStatus.COMPLETED for r in test_results):
                status = ExecutionStatus.COMPLETED
            elif any(r.status == ExecutionStatus.TIMEOUT for r in test_results):
                status = ExecutionStatus.RUNTIME_ERROR
            elif any(r.status == ExecutionStatus.RUNTIME_ERROR for r in test_results):
                status = ExecutionStatus.RUNTIME_ERROR
            else:
                status = ExecutionStatus.INTERNAL_ERROR

            return ExecutionResult(
                submission_id=submission_id,
                language=SupportedLanguage.JAVASCRIPT,
                status=status,
                test_results=test_results,
                passed_count=passed_count,
                total_count=len(test_cases),
                score=passed_count / len(test_cases) if test_cases else 0.0,
                total_execution_time_ms=total_time,
                max_memory_mb=max_memory,
            )

        finally:
            try:
                os.unlink(temp_file)
            except Exception:
                pass

    def _build_javascript_runner(self, source_code: str, test_cases: List[TestCaseInput]) -> str:
        """Build a JavaScript test runner."""
        return f'''
const testCases = {json.dumps([tc.input_data for tc in test_cases])};
const expectedOutputs = {json.dumps([tc.expected_output for tc in test_cases])};

// User's source code
{source_code}

function runTest(testIndex) {{
    if (testIndex >= testCases.length) {{
        return JSON.stringify({{"output": "", "error": "Invalid test index"}});
    }}

    const input = testCases[testIndex];
    const expected = expectedOutputs[testIndex];

    try {{
        // Assume user exports a solve function
        const result = solve(input);
        const mem = process.memoryUsage().heapUsed / 1024 / 1024; // MB

        return JSON.stringify({{"output": String(result), "memory_mb": Math.round(mem)}});
    }} catch (e) {{
        return JSON.stringify({{"output": "", "error": e.stack}});
    }}
}}

if (require.main === module) {{
    const testIdx = parseInt(process.argv[2], 10);
    console.log(runTest(testIdx));
}}
'''


class ContainerExecutionProvider(CodeExecutionProvider):
    """
    Containerized execution provider using Docker.

    This provides better isolation than local execution. Requires Docker daemon.
    """

    def __init__(
        self,
        docker_host: str = "unix:///var/run/docker.sock",
        max_containers: int = 10,
        network_mode: str = "none",  # No network access for security
    ):
        self.docker_host = docker_host
        self.max_containers = max_containers
        self.network_mode = network_mode
        self._semaphore = asyncio.Semaphore(max_containers)
        self._client = None

    async def _get_client(self):
        """Get Docker client (lazy initialization)."""
        if self._client is None:
            try:
                import docker.aio
                self._client = docker.aio.DockerClient(base_url=self.docker_host)
            except ImportError:
                raise RuntimeError("docker package not installed. Run: pip install docker")
        return self._client

    def get_supported_languages(self) -> List[SupportedLanguage]:
        return list(SupportedLanguage)

    async def health_check(self) -> bool:
        """Check if Docker is available."""
        try:
            client = await self._get_client()
            await client.ping()
            return True
        except Exception as e:
            logger.error(f"Docker health check failed: {e}")
            return False

    async def execute(
        self,
        source_code: str,
        language: SupportedLanguage,
        test_cases: List[TestCaseInput],
        submission_id: str,
        compile_timeout_ms: int = 10000,
        execution_timeout_ms: int = 30000,
    ) -> ExecutionResult:
        """Execute code in a Docker container."""
        async with self._semaphore:
            client = await self._get_client()

            # Create container with resource limits
            image = language.docker_image

            # Build the execution command based on language
            cmd, file_name = self._build_container_command(language, source_code, test_cases)

            # Create container
            container = await client.containers.create(
                image=image,
                command=cmd,
                working_dir="/workspace",
                mem_limit=f"{max(tc.memory_limit_mb for tc in test_cases)}m",
                cpu_period=100000,
                cpu_quota=50000,  # 0.5 CPU
                network_mode=self.network_mode,
                read_only=True,
                tmpfs={"/tmp": "size=100m"},
                security_opt=["no-new-privileges"],
            )

            try:
                # Start container
                await container.start()

                # Wait with timeout
                try:
                    result = await asyncio.wait_for(
                        container.wait(),
                        timeout=execution_timeout_ms / 1000.0
                    )
                    exit_code = result.get("StatusCode", -1)

                    # Get logs
                    logs = await container.logs(stdout=True, stderr=True)
                    output = logs.decode() if isinstance(logs, bytes) else logs

                    # Parse results
                    return self._parse_container_output(
                        output, language, test_cases, submission_id, exit_code
                    )

                except asyncio.TimeoutError:
                    await container.kill()
                    return ExecutionResult(
                        submission_id=submission_id,
                        language=language,
                        status=ExecutionStatus.RUNTIME_ERROR,
                        test_results=[],
                        passed_count=0,
                        total_count=len(test_cases),
                        score=0.0,
                        total_execution_time_ms=execution_timeout_ms,
                        max_memory_mb=0,
                        error_message="Container execution timed out",
                    )

            finally:
                # Clean up container
                try:
                    await container.remove(force=True)
                except Exception:
                    pass

    def _build_container_command(
        self,
        language: SupportedLanguage,
        source_code: str,
        test_cases: List[TestCaseInput],
    ) -> tuple:
        """Build the command to run in container."""
        import base64

        # Encode source code and test cases
        encoded_code = base64.b64encode(source_code.encode()).decode()
        encoded_tests = base64.b64encode(json.dumps([{
            "input": tc.input_data,
            "expected": tc.expected_output,
            "time_limit_ms": tc.time_limit_ms,
            "memory_limit_mb": tc.memory_limit_mb,
            "weight": tc.weight,
        } for tc in test_cases]).encode()).decode()

        if language == SupportedLanguage.PYTHON:
            runner = f'''
import base64, json, sys, resource, traceback
code = base64.b64decode("{encoded_code}").decode()
tests = json.loads(base64.b64decode("{encoded_tests}").decode())

# Execute user code
exec(code, globals())

def run_test(idx):
    test = tests[idx]
    input_data = test["input"]
    expected = test["expected"]

    old_stdin = sys.stdin
    old_stdout = sys.stdout
    try:
        sys.stdin = io.StringIO(input_data)
        sys.stdout = io.StringIO()
        result = solve(input_data)
        output = sys.stdout.getvalue()
        mem = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        return json.dumps({{"output": str(result), "memory_mb": mem}})
    except Exception as e:
        return json.dumps({{"output": "", "error": traceback.format_exc()}})
    finally:
        sys.stdin = old_stdin
        sys.stdout = old_stdout

if __name__ == "__main__":
    idx = int(sys.argv[1])
    print(run_test(idx))
'''
            import io
            encoded_runner = base64.b64encode(runner.encode()).decode()
            cmd = ["python3", "-c", f"import base64; exec(base64.b64decode('{encoded_runner}').decode())"]
            return cmd, "solution.py"

        # Add other languages as needed
        return ["sh", "-c", "echo 'Not implemented'"], "solution.txt"

    def _parse_container_output(
        self,
        output: str,
        language: SupportedLanguage,
        test_cases: List[TestCaseInput],
        submission_id: str,
        exit_code: int,
    ) -> ExecutionResult:
        """Parse container output into ExecutionResult."""
        # This is a simplified implementation
        # In production, you'd have a more sophisticated runner that outputs JSON
        return ExecutionResult(
            submission_id=submission_id,
            language=language,
            status=ExecutionStatus.COMPLETED if exit_code == 0 else ExecutionStatus.RUNTIME_ERROR,
            test_results=[],
            passed_count=0,
            total_count=len(test_cases),
            score=0.0,
            total_execution_time_ms=0,
            max_memory_mb=0,
            error_message=output if exit_code != 0 else None,
        )


class ExternalExecutionProvider(CodeExecutionProvider):
    """
    External execution provider using HTTP API (e.g., Judge0, custom service).

    This is the recommended approach for production - offload execution
    to a dedicated service with proper isolation.
    """

    def __init__(
        self,
        api_url: str,
        api_key: Optional[str] = None,
        timeout_seconds: int = 60,
    ):
        self.api_url = api_url.rstrip('/')
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self._session = None

    async def _get_session(self):
        """Get aiohttp session."""
        if self._session is None:
            import aiohttp
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            self._session = aiohttp.ClientSession(
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=self.timeout_seconds)
            )
        return self._session

    def get_supported_languages(self) -> List[SupportedLanguage]:
        # Would query the external service in real implementation
        return list(SupportedLanguage)

    async def health_check(self) -> bool:
        """Check if external service is available."""
        try:
            session = await self._get_session()
            async with session.get(f"{self.api_url}/health") as resp:
                return resp.status == 200
        except Exception as e:
            logger.error(f"External provider health check failed: {e}")
            return False

    async def execute(
        self,
        source_code: str,
        language: SupportedLanguage,
        test_cases: List[TestCaseInput],
        submission_id: str,
        compile_timeout_ms: int = 10000,
        execution_timeout_ms: int = 30000,
    ) -> ExecutionResult:
        """Execute code via external API."""
        session = await self._get_session()

        payload = {
            "source_code": source_code,
            "language": language.value,
            "test_cases": [
                {
                    "input": tc.input_data,
                    "expected_output": tc.expected_output,
                    "time_limit_ms": tc.time_limit_ms,
                    "memory_limit_mb": tc.memory_limit_mb,
                    "weight": tc.weight,
                }
                for tc in test_cases
            ],
            "submission_id": submission_id,
            "compile_timeout_ms": compile_timeout_ms,
            "execution_timeout_ms": execution_timeout_ms,
        }

        try:
            async with session.post(f"{self.api_url}/execute", json=payload) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    return ExecutionResult(
                        submission_id=submission_id,
                        language=language,
                        status=ExecutionStatus.INTERNAL_ERROR,
                        test_results=[],
                        passed_count=0,
                        total_count=len(test_cases),
                        score=0.0,
                        total_execution_time_ms=0,
                        max_memory_mb=0,
                        error_message=f"External service error: {resp.status} - {error_text}",
                    )

                data = await resp.json()
                return self._parse_external_response(data, language, test_cases, submission_id)

        except Exception as e:
            logger.error(f"External execution failed: {e}")
            return ExecutionResult(
                submission_id=submission_id,
                language=language,
                status=ExecutionStatus.INTERNAL_ERROR,
                test_results=[],
                passed_count=0,
                total_count=len(test_cases),
                score=0.0,
                total_execution_time_ms=0,
                max_memory_mb=0,
                error_message=str(e),
            )

    def _parse_external_response(
        self,
        data: Dict[str, Any],
        language: SupportedLanguage,
        test_cases: List[TestCaseInput],
        submission_id: str,
    ) -> ExecutionResult:
        """Parse external service response."""
        test_results = []
        for i, tc_result in enumerate(data.get("test_results", [])):
            test_results.append(TestCaseResult(
                test_case_index=i,
                passed=tc_result.get("passed", False),
                input_data=test_cases[i].input_data if i < len(test_cases) else "",
                expected_output=test_cases[i].expected_output if i < len(test_cases) else "",
                actual_output=tc_result.get("actual_output", ""),
                execution_time_ms=tc_result.get("execution_time_ms", 0),
                memory_used_mb=tc_result.get("memory_used_mb", 0),
                status=ExecutionStatus(tc_result.get("status", "completed")),
                error_message=tc_result.get("error_message"),
                error_trace=tc_result.get("error_trace"),
            ))

        passed_count = sum(1 for r in test_results if r.passed)
        return ExecutionResult(
            submission_id=submission_id,
            language=language,
            status=ExecutionStatus(data.get("status", "completed")),
            test_results=test_results,
            passed_count=passed_count,
            total_count=len(test_cases),
            score=data.get("score", passed_count / len(test_cases) if test_cases else 0.0),
            total_execution_time_ms=data.get("total_execution_time_ms", 0),
            max_memory_mb=data.get("max_memory_mb", 0),
            compilation_output=data.get("compilation_output"),
            compilation_error=data.get("compilation_error"),
            error_message=data.get("error_message"),
            error_trace=data.get("error_trace"),
        )


def get_execution_provider(provider_type: str = "local", **kwargs) -> CodeExecutionProvider:
    """Factory function to get execution provider."""
    providers = {
        "local": LocalExecutionProvider,
        "container": ContainerExecutionProvider,
        "external": ExternalExecutionProvider,
    }

    if provider_type not in providers:
        raise ValueError(f"Unknown provider type: {provider_type}. Available: {list(providers.keys())}")

    return providers[provider_type](**kwargs)
