"""Retain future-error algebra for diagnosis; never use it to choose a policy."""
import torch
from calibrate_output_v2 import condition_mask


def correction_diagnostics(name, raw, predicted, copied, target, motion, policy, captures, delta):
    residual = target.double()-copied.double()
    copy_errors = residual.square().mean((2,3,4))
    correction = raw.double()-copied.double()
    energy = correction.square().mean((2,3,4))
    cross = (correction*residual).mean((2,3,4))
    active = (condition_mask(motion,policy['threshold']) if policy['alpha_float32'] > 0
              else torch.zeros(len(motion),dtype=torch.bool))
    alpha = active.double()[:,None]*policy['alpha_float32']
    ideal = alpha.square()*energy-2*alpha*cross
    actual = (predicted.double()-target.double()).square().mean((2,3,4))-copy_errors
    upper = alpha.square()*energy+2*alpha*torch.sqrt(energy*copy_errors)
    bound_violation = float((ideal-upper).clamp(min=0).max())
    if bound_violation > 1e-12:
        raise ValueError('independent fixed-forecast algebra check failed')
    return {'schema':'hepta.conservative-round2-correction-diagnostics.v1','model':name,
        'capture_order':captures,'window_starts':list(range(17)),'horizons':[1,2,3,4],
        'context_motion':motion.tolist(),'active':active.tolist(),'alpha_float32':policy['alpha_float32'],
        'correction_energy_by_horizon':energy.tolist(),'correction_target_inner_product_by_horizon':cross.tolist(),
        'copy_error_by_horizon':copy_errors.tolist(),'ideal_real_arithmetic_excess_by_horizon':ideal.tolist(),
        'actual_f32_excess_by_horizon':actual.tolist(),'real_arithmetic_upper_bound_by_horizon':upper.tolist(),
        'max_absolute_f32_identity_residual':float((actual-ideal).abs().max()),
        'max_positive_real_bound_violation':bound_violation,'gated_prediction_max_abs_delta':delta,
        'no_future_quantity_used_by_gate':True,'future_error_bound_not_an_inference_guarantee':True}
