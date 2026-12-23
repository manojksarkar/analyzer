"""What a run is set up with, one line per block, for the start of every log. Never shows a secret."""

from urllib.parse import urlsplit, urlunsplit

from analyzer.config.models import Config, LlmServer, Toolchain

HIDDEN = "***"


def banner(config: Config) -> str:
    document = config.document
    lines = [_llm_server_line(config.server.llm), _toolchain_line(config.server.toolchain)]
    lines.append(f"clang: std={document.clang.std} args={len(document.clang.args)}")
    lines.append(f"llm: enabled={str(document.llm.enabled).lower()} batch_size={document.llm.batch_size}")
    for name, layer in sorted(document.layers.items()):
        components = sum(len(group) for group in layer.groups.values())
        lines.append(f"layer {name}: path={layer.path} groups={len(layer.groups)} components={components}")
    return "\n".join(lines)


def hide_url_password(url: str) -> str:
    parts = urlsplit(url)
    if parts.password is None:
        return url
    host = parts.hostname or ""
    port = f":{parts.port}" if parts.port else ""
    netloc = f"{parts.username}:{HIDDEN}@{host}{port}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


def _llm_server_line(llm: LlmServer | None) -> str:
    if llm is None:
        return "llm server: none (run with --no-llm)"
    key = HIDDEN if llm.api_key is not None else "none"
    return (
        f"llm server: provider={llm.provider} url={hide_url_password(llm.base_url)} model={llm.model} "
        f"api_key={key} timeout={llm.timeout_s:g}s in_flight={llm.max_in_flight} pause={llm.pause_s:g}s "
        f"headers={','.join(sorted(llm.headers)) or 'none'}"
    )


def _toolchain_line(toolchain: Toolchain) -> str:
    libclang = toolchain.libclang_path or "bundled"
    include = toolchain.clang_include or "none"
    return f"toolchain: libclang={libclang} clang_include={include} node={toolchain.node_path}"
