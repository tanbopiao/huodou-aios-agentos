"""算子包：导入全部实现类并挂载到全局注册表。

元数据（id/code/layer/status/schema/...）始终来自 registry_seed/operators_27.json；
此处仅注册实现类与 operator_id 的绑定关系。
"""

from ..core.registry import get_registry

from .layer01_truth.op01_p4_truth_reconcile import Op01TruthReconcile
from .layer01_truth.op02_p7_external_anchor import Op02ExternalAnchor
from .layer01_truth.op03_truth_distill import Op03TruthDistill
from .layer02_manifold.op04_riemann_metric import Op04RiemannMetric
from .layer02_manifold.op05_smbs_steady_map import Op05SmbsSteadyMap
from .layer02_manifold.op06_drift_inspect import Op06DriftInspect
from .layer03_graph.op07_entity_relation_extract import Op07EntityRelationExtract
from .layer03_graph.op08_kg_completion import Op08KgCompletion
from .layer03_graph.op09_cross_doc_entity_link import Op09CrossDocEntityLink
from .layer04_causal.op10_causal_traceback import Op10CausalTraceback
from .layer04_causal.op11_singularity_probability import Op11SingularityProbability
from .layer04_causal.op12_causal_intervention_sim import Op12CausalInterventionSim
from .layer05_cte.op13_causal_to_truth import Op13CausalToTruth
from .layer05_cte.op14_truth_to_evolution import Op14TruthToEvolution
from .layer05_cte.op15_evolution_to_causal import Op15EvolutionToCausal
from .layer06_archive.op16_four_layer_split import Op16FourLayerSplit
from .layer06_archive.op17_nine_metaclass_classify import Op17NineMetaclassClassify
from .layer06_archive.op18_merkle_dag_chain import Op18MerkleDagChain
from .layer07_reconcile.op19_feishu_m9_ledger_reconcile import Op19FeishuM9LedgerReconcile
from .layer08_security.op20_efuse_fuse_trigger import Op20EfuseFuseTrigger
from .layer08_security.op21_zkp_privacy_verify import Op21ZkpPrivacyVerify
from .layer09_decision.op22_option_generate_eval import Op22OptionGenerateEval
from .layer09_decision.op23_risk_identify_classify import Op23RiskIdentifyClassify
from .layer09_decision.op24_legal_opinion_draft import Op24LegalOpinionDraft
from .layer10_entity.op25_lv6_multiagent_sim_constraint import Op25Lv6MultiagentSimConstraint
from .layer10_entity.op26_role_metarule_isolation import Op26RoleMetaruleIsolation
from .layer10_entity.op27_keyframe_9x16_consistency import Op27Keyframe9x16Consistency

_OPERATOR_CLASSES = [
    Op01TruthReconcile,
    Op02ExternalAnchor,
    Op03TruthDistill,
    Op04RiemannMetric,
    Op05SmbsSteadyMap,
    Op06DriftInspect,
    Op07EntityRelationExtract,
    Op08KgCompletion,
    Op09CrossDocEntityLink,
    Op10CausalTraceback,
    Op11SingularityProbability,
    Op12CausalInterventionSim,
    Op13CausalToTruth,
    Op14TruthToEvolution,
    Op15EvolutionToCausal,
    Op16FourLayerSplit,
    Op17NineMetaclassClassify,
    Op18MerkleDagChain,
    Op19FeishuM9LedgerReconcile,
    Op20EfuseFuseTrigger,
    Op21ZkpPrivacyVerify,
    Op22OptionGenerateEval,
    Op23RiskIdentifyClassify,
    Op24LegalOpinionDraft,
    Op25Lv6MultiagentSimConstraint,
    Op26RoleMetaruleIsolation,
    Op27Keyframe9x16Consistency,
]

_registry = get_registry()
for _cls in _OPERATOR_CLASSES:
    _registry.register(_cls)

__all__ = [cls.__name__ for cls in _OPERATOR_CLASSES]
