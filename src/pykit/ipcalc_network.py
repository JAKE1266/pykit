"""子网计算:信息汇总、切分、包含判断(标准库 :mod:`ipaddress`)。

可用主机数的特殊约定(/31 有 2 个可用地址、/32 有 1 个,与主流工具一致);
其余网络扣除网络地址与广播地址。
"""

from __future__ import annotations

import ipaddress

_MAX_SPLIT_RESULTS = 4096


def network_info(cidr: str) -> dict:
    """解析 CIDR(容忍主机位非零,自动归一化),返回可 JSON 化的信息字典。"""
    if not isinstance(cidr, str):
        raise TypeError(f"cidr 必须是字符串,得到:{type(cidr).__name__}")
    net = ipaddress.ip_network(cidr.strip(), strict=False)
    total = net.num_addresses
    prefix = net.prefixlen
    max_prefix = net.max_prefixlen

    if prefix == max_prefix:
        usable = 1
        first = last = net.network_address
    elif prefix == max_prefix - 1:
        usable = 2
        first = net.network_address
        last = net.broadcast_address
    else:
        usable = total - 2
        first = net.network_address + 1
        last = net.broadcast_address - 1

    return {
        "cidr": str(net),
        "network": str(net.network_address),
        "broadcast": str(net.broadcast_address),
        "netmask": str(net.netmask),
        "hostmask": str(net.hostmask),
        "prefix": prefix,
        "version": net.version,
        "total_addresses": total,
        "usable_hosts": usable,
        "first_host": str(first) if usable else None,
        "last_host": str(last) if usable else None,
        "is_private": net.is_private,
    }


def split_network(cidr: str, new_prefix: int) -> list:
    """把网络切分为 ``new_prefix`` 前缀的子网,返回 CIDR 字符串列表。

    结果超过 4096 个时抛 ``ValueError``(避免内存爆炸)。
    """
    net = ipaddress.ip_network(str(cidr).strip(), strict=False)
    max_prefix = net.max_prefixlen
    if not isinstance(new_prefix, int) or not (0 <= new_prefix <= max_prefix):
        raise ValueError(
            f"新前缀必须在 0-{max_prefix} 之间:{new_prefix!r}")
    if new_prefix <= net.prefixlen:
        raise ValueError(
            f"新前缀必须大于当前前缀 {net.prefixlen}(切分子网只能更小):{new_prefix}")
    count = 2 ** (new_prefix - net.prefixlen)
    if count > _MAX_SPLIT_RESULTS:
        raise ValueError(
            f"切分将产生 {count} 个子网,超过上限 {_MAX_SPLIT_RESULTS};请提高新前缀")
    return [str(sub) for sub in net.subnets(new_prefix=new_prefix)]


def contains(cidr: str, address: str) -> bool:
    """判断地址(或网络)是否落在 ``cidr`` 内。版本不匹配抛 ``ValueError``。"""
    net = ipaddress.ip_network(str(cidr).strip(), strict=False)
    addr = ipaddress.ip_address(str(address).strip())
    if addr.version != net.version:
        raise ValueError(
            f"地址版本不匹配:网络是 IPv{net.version},地址是 IPv{addr.version}")
    return addr in net
