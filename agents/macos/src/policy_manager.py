"""
macOS Policy Manager
Manages IPsec policies and packet filtering on macOS
"""

import subprocess
import logging
import plistlib
import tempfile
import os
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from pathlib import Path
from enum import Enum

logger = logging.getLogger(__name__)


class PolicyAction(Enum):
    """Policy action types."""
    ALLOW = "allow"
    DENY = "deny"
    ENCRYPT = "encrypt"
    BYPASS = "bypass"


class Protocol(Enum):
    """Protocol types."""
    ANY = 0
    ICMP = 1
    TCP = 6
    UDP = 17
    ESP = 50
    AH = 51


@dataclass
class PolicyRule:
    """IPsec policy rule."""
    name: str
    action: PolicyAction
    
    # Source
    source_address: str = "any"
    source_port: Optional[int] = None
    source_port_range: Optional[tuple] = None
    
    # Destination
    dest_address: str = "any"
    dest_port: Optional[int] = None
    dest_port_range: Optional[tuple] = None
    
    # Protocol
    protocol: Protocol = Protocol.ANY
    
    # IPsec settings (for encrypt action)
    tunnel_name: Optional[str] = None
    
    # Priority (lower = higher priority)
    priority: int = 1000
    
    # Direction
    direction: str = "both"  # in, out, both
    
    # Options
    enabled: bool = True
    log_matches: bool = False


class MacOSPolicyManager:
    """
    Manages IPsec policies and packet filtering on macOS.
    Uses pf (Packet Filter) and configuration profiles.
    """
    
    # PF configuration paths
    PF_CONF = Path("/etc/pf.conf")
    PF_ANCHORS = Path("/etc/pf.anchors")
    ANCHOR_NAME = "com.ipsec.agent"
    
    def __init__(self):
        """Initialize policy manager."""
        self._policies: Dict[str, PolicyRule] = {}
        self._check_pf()
    
    def _check_pf(self) -> bool:
        """Check if pf is available."""
        result = subprocess.run(
            ["pfctl", "-s", "info"],
            capture_output=True
        )
        return result.returncode == 0
    
    def _run_pfctl(
        self,
        args: List[str],
        input_data: Optional[str] = None
    ) -> subprocess.CompletedProcess:
        """
        Run pfctl command.
        
        Args:
            args: Command arguments
            input_data: Optional input data
            
        Returns:
            Command result
        """
        cmd = ["pfctl"] + args
        logger.debug(f"Running: {' '.join(cmd)}")
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            input=input_data
        )
        
        if result.returncode != 0 and "ALTQ" not in result.stderr:
            logger.error(f"pfctl error: {result.stderr}")
        
        return result
    
    def enable_pf(self) -> bool:
        """
        Enable packet filter.
        
        Returns:
            True if successful
        """
        result = self._run_pfctl(["-e"])
        if result.returncode == 0 or "already enabled" in result.stderr:
            logger.info("Packet filter enabled")
            return True
        return False
    
    def disable_pf(self) -> bool:
        """
        Disable packet filter.
        
        Returns:
            True if successful
        """
        result = self._run_pfctl(["-d"])
        return result.returncode == 0
    
    def add_policy(self, policy: PolicyRule) -> bool:
        """
        Add a policy rule.
        
        Args:
            policy: Policy rule to add
            
        Returns:
            True if successful
        """
        logger.info(f"Adding policy: {policy.name}")
        
        self._policies[policy.name] = policy
        return self._apply_policies()
    
    def remove_policy(self, name: str) -> bool:
        """
        Remove a policy rule.
        
        Args:
            name: Policy name
            
        Returns:
            True if successful
        """
        if name in self._policies:
            del self._policies[name]
            return self._apply_policies()
        return False
    
    def get_policy(self, name: str) -> Optional[PolicyRule]:
        """
        Get a policy rule.
        
        Args:
            name: Policy name
            
        Returns:
            Policy rule or None
        """
        return self._policies.get(name)
    
    def list_policies(self) -> List[PolicyRule]:
        """
        List all policies.
        
        Returns:
            List of policy rules
        """
        return list(self._policies.values())
    
    def clear_policies(self) -> bool:
        """
        Clear all policies.
        
        Returns:
            True if successful
        """
        self._policies.clear()
        return self._apply_policies()
    
    def _apply_policies(self) -> bool:
        """Apply all policies to pf."""
        try:
            # Generate pf rules
            rules = self._generate_pf_rules()
            
            # Write anchor file
            anchor_path = self.PF_ANCHORS / self.ANCHOR_NAME
            anchor_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(anchor_path, 'w') as f:
                f.write(rules)
            
            # Load anchor
            result = self._run_pfctl([
                "-a", self.ANCHOR_NAME,
                "-f", str(anchor_path)
            ])
            
            if result.returncode == 0:
                logger.info("Policies applied successfully")
                return True
            else:
                logger.error(f"Failed to apply policies: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"Error applying policies: {e}")
            return False
    
    def _generate_pf_rules(self) -> str:
        """Generate pf rules from policies."""
        rules = [
            "# IPsec Agent Packet Filter Rules",
            "# Auto-generated - do not edit directly",
            ""
        ]
        
        # Sort by priority
        sorted_policies = sorted(
            self._policies.values(),
            key=lambda p: p.priority
        )
        
        for policy in sorted_policies:
            if not policy.enabled:
                continue
            
            rule = self._policy_to_pf_rule(policy)
            if rule:
                rules.append(f"# {policy.name}")
                rules.append(rule)
                rules.append("")
        
        return "\n".join(rules)
    
    def _policy_to_pf_rule(self, policy: PolicyRule) -> str:
        """Convert policy to pf rule."""
        parts = []
        
        # Action
        if policy.action == PolicyAction.ALLOW:
            parts.append("pass")
        elif policy.action == PolicyAction.DENY:
            parts.append("block")
        elif policy.action == PolicyAction.ENCRYPT:
            # For encrypt, we pass but tag for IPsec
            parts.append("pass")
        elif policy.action == PolicyAction.BYPASS:
            parts.append("pass quick")
        
        # Direction
        if policy.direction == "in":
            parts.append("in")
        elif policy.direction == "out":
            parts.append("out")
        # both = no direction specified
        
        # Quick (for high priority rules)
        if policy.priority < 100:
            if "quick" not in parts:
                parts.append("quick")
        
        # Protocol
        if policy.protocol != Protocol.ANY:
            parts.append(f"proto {policy.protocol.name.lower()}")
        
        # Source
        if policy.source_address != "any":
            parts.append(f"from {policy.source_address}")
            if policy.source_port:
                parts.append(f"port {policy.source_port}")
            elif policy.source_port_range:
                parts.append(f"port {policy.source_port_range[0]}:{policy.source_port_range[1]}")
        
        # Destination
        if policy.dest_address != "any":
            parts.append(f"to {policy.dest_address}")
            if policy.dest_port:
                parts.append(f"port {policy.dest_port}")
            elif policy.dest_port_range:
                parts.append(f"port {policy.dest_port_range[0]}:{policy.dest_port_range[1]}")
        
        # Logging
        if policy.log_matches:
            parts.append("log")
        
        # Tag for IPsec (if encrypt action)
        if policy.action == PolicyAction.ENCRYPT and policy.tunnel_name:
            parts.append(f"tag ipsec-{policy.tunnel_name}")
        
        return " ".join(parts)
    
    def get_pf_status(self) -> Dict[str, Any]:
        """
        Get packet filter status.
        
        Returns:
            Status information
        """
        result = self._run_pfctl(["-s", "info"])
        
        status = {
            "enabled": False,
            "states": 0,
            "rules": 0
        }
        
        if result.returncode == 0:
            output = result.stdout
            
            if "Status: Enabled" in output:
                status["enabled"] = True
            
            # Parse state table entries
            for line in output.splitlines():
                if "current entries" in line:
                    try:
                        status["states"] = int(line.split()[0])
                    except (ValueError, IndexError):
                        pass
        
        return status
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get policy statistics.
        
        Returns:
            Statistics information
        """
        result = self._run_pfctl(["-s", "rules", "-v"])
        
        stats = {
            "rules": [],
            "total_evaluations": 0,
            "total_packets": 0,
            "total_bytes": 0
        }
        
        if result.returncode == 0:
            for line in result.stdout.splitlines():
                if line.strip().startswith(("pass", "block")):
                    stats["rules"].append(line.strip())
                if "evaluations" in line:
                    try:
                        parts = line.split()
                        for i, part in enumerate(parts):
                            if part == "evaluations:":
                                stats["total_evaluations"] = int(parts[i + 1])
                            elif part == "packets:":
                                stats["total_packets"] = int(parts[i + 1])
                            elif part == "bytes:":
                                stats["total_bytes"] = int(parts[i + 1])
                    except (ValueError, IndexError):
                        pass
        
        return stats
    
    def flush_states(self) -> bool:
        """
        Flush all pf states.
        
        Returns:
            True if successful
        """
        result = self._run_pfctl(["-F", "states"])
        return result.returncode == 0
    
    def add_ipsec_bypass(self, ports: List[int] = None) -> bool:
        """
        Add rules to bypass IPsec-related traffic.
        
        Args:
            ports: Ports to bypass (default: IKE ports)
            
        Returns:
            True if successful
        """
        ports = ports or [500, 4500]  # IKE and NAT-T
        
        for port in ports:
            rule = PolicyRule(
                name=f"ipsec-bypass-{port}",
                action=PolicyAction.BYPASS,
                protocol=Protocol.UDP,
                dest_port=port,
                priority=10
            )
            self._policies[rule.name] = rule
        
        # Bypass ESP
        esp_rule = PolicyRule(
            name="ipsec-bypass-esp",
            action=PolicyAction.BYPASS,
            protocol=Protocol.ESP,
            priority=10
        )
        self._policies[esp_rule.name] = esp_rule
        
        return self._apply_policies()
    
    def create_traffic_selector_policy(
        self,
        tunnel_name: str,
        local_subnets: List[str],
        remote_subnets: List[str]
    ) -> bool:
        """
        Create policies for traffic selectors.
        
        Args:
            tunnel_name: Tunnel name
            local_subnets: Local subnets
            remote_subnets: Remote subnets
            
        Returns:
            True if successful
        """
        priority = 100
        
        for local_net in local_subnets:
            for remote_net in remote_subnets:
                # Outbound
                out_rule = PolicyRule(
                    name=f"{tunnel_name}-out-{local_net}-{remote_net}".replace("/", "_"),
                    action=PolicyAction.ENCRYPT,
                    source_address=local_net,
                    dest_address=remote_net,
                    tunnel_name=tunnel_name,
                    direction="out",
                    priority=priority
                )
                self._policies[out_rule.name] = out_rule
                
                # Inbound
                in_rule = PolicyRule(
                    name=f"{tunnel_name}-in-{remote_net}-{local_net}".replace("/", "_"),
                    action=PolicyAction.ALLOW,
                    source_address=remote_net,
                    dest_address=local_net,
                    direction="in",
                    priority=priority
                )
                self._policies[in_rule.name] = in_rule
                
                priority += 1
        
        return self._apply_policies()
    
    def remove_tunnel_policies(self, tunnel_name: str) -> bool:
        """
        Remove all policies for a tunnel.
        
        Args:
            tunnel_name: Tunnel name
            
        Returns:
            True if successful
        """
        to_remove = [
            name for name in self._policies
            if name.startswith(f"{tunnel_name}-")
        ]
        
        for name in to_remove:
            del self._policies[name]
        
        return self._apply_policies()
    
    def export_policies(self) -> Dict[str, Any]:
        """
        Export policies to dictionary.
        
        Returns:
            Policies dictionary
        """
        return {
            name: {
                "name": p.name,
                "action": p.action.value,
                "source_address": p.source_address,
                "source_port": p.source_port,
                "dest_address": p.dest_address,
                "dest_port": p.dest_port,
                "protocol": p.protocol.value,
                "tunnel_name": p.tunnel_name,
                "priority": p.priority,
                "direction": p.direction,
                "enabled": p.enabled
            }
            for name, p in self._policies.items()
        }
    
    def import_policies(self, policies: Dict[str, Any]) -> bool:
        """
        Import policies from dictionary.
        
        Args:
            policies: Policies dictionary
            
        Returns:
            True if successful
        """
        self._policies.clear()
        
        for name, data in policies.items():
            policy = PolicyRule(
                name=data["name"],
                action=PolicyAction(data["action"]),
                source_address=data.get("source_address", "any"),
                source_port=data.get("source_port"),
                dest_address=data.get("dest_address", "any"),
                dest_port=data.get("dest_port"),
                protocol=Protocol(data.get("protocol", 0)),
                tunnel_name=data.get("tunnel_name"),
                priority=data.get("priority", 1000),
                direction=data.get("direction", "both"),
                enabled=data.get("enabled", True)
            )
            self._policies[name] = policy
        
        return self._apply_policies()


def main():
    """Test policy manager."""
    logging.basicConfig(level=logging.DEBUG)
    
    manager = MacOSPolicyManager()
    
    # Get status
    status = manager.get_pf_status()
    print(f"PF Status: {status}")
    
    # Example policy
    policy = PolicyRule(
        name="test-block",
        action=PolicyAction.DENY,
        dest_address="192.168.100.0/24",
        protocol=Protocol.TCP,
        dest_port=80
    )
    
    print(f"Generated rule: {manager._policy_to_pf_rule(policy)}")


if __name__ == "__main__":
    main()
