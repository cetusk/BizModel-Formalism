import BizModelFormalism

/-!
# Axiom & Sorry Audit

Every theorem below is checked by Lean's kernel via `#print axioms`.
Only Lean's standard axioms (`propext`, `Classical.choice`, `Quot.sound`) are allowed.
-/

-- Chapter 2
#print axioms BizModelFormalism.Ch02.cost_change_is_admin_only
#print axioms BizModelFormalism.Ch02.prop_implementable
#print axioms BizModelFormalism.Ch02.not_implementable_of_indistinguishable

-- Chapter 3
#print axioms BizModelFormalism.Ch03.prop_kappa_antisym
#print axioms BizModelFormalism.Ch03.cor_kappa_nets_out_sum
#print axioms BizModelFormalism.Ch03.cor_kappa_nets_out_W
#print axioms BizModelFormalism.Ch03.cor_no_uniform_direction
#print axioms BizModelFormalism.Ch03.prop_kappa_additive
#print axioms BizModelFormalism.Ch03.prop_kappa_tau
#print axioms BizModelFormalism.Ch03.prop_cash_equiv_net
#print axioms BizModelFormalism.Ch03.prop_kappa_K_excluded

-- Chapter 4
#print axioms BizModelFormalism.Ch04.prop_pathwise_counterexample
#print axioms BizModelFormalism.Ch04.cor_insolvency_with_profit
#print axioms BizModelFormalism.Ch04.prop_ccc_structure
#print axioms BizModelFormalism.Ch04.cor_ccc_weighted
#print axioms BizModelFormalism.Ch04.cor_ccc_change
#print axioms BizModelFormalism.Ch04.prop_fundamental
#print axioms BizModelFormalism.Ch04.cor_rmax
#print axioms BizModelFormalism.Ch04.cor_zero_equity
#print axioms BizModelFormalism.Ch04.prop_peak
#print axioms BizModelFormalism.Ch04.prop_fcf
#print axioms BizModelFormalism.Ch04.cor_gstar
#print axioms BizModelFormalism.Ch04.prop_depletion_ode
#print axioms BizModelFormalism.Ch04.prop_depletion_hits_zero
#print axioms BizModelFormalism.Ch04.prop_tau_substitution

-- Chapter 5
#print axioms BizModelFormalism.Ch05.prop_pooling_formula
#print axioms BizModelFormalism.Ch05.prop_pooling_limit
#print axioms BizModelFormalism.Ch05.prop_capacity
#print axioms BizModelFormalism.Ch05.prop_discount
#print axioms BizModelFormalism.Ch05.surplus_three_way_decomp
#print axioms BizModelFormalism.Ch05.cognitive_decay_and_halflife
#print axioms BizModelFormalism.Ch05.prop_cog_cash_neutral
#print axioms BizModelFormalism.Ch05.cor_cog_bounded

-- Chapter 6
#print axioms BizModelFormalism.Ch06.prop_ruin_prob_exponent
#print axioms BizModelFormalism.Ch06.cor_buffer_min_cash
#print axioms BizModelFormalism.Ch06.cor_buffer_min_growth
#print axioms BizModelFormalism.Ch06.prop_negative_ccc_run
#print axioms BizModelFormalism.Ch06.prop_fcf_dynamic
#print axioms BizModelFormalism.Ch06.prop_fcf_dynamic_gstar
#print axioms BizModelFormalism.Ch06.prop_transition_valley
#print axioms BizModelFormalism.Ch06.prop_factoring_threshold_deriv
#print axioms BizModelFormalism.Ch06.prop_factoring_threshold_mono
#print axioms BizModelFormalism.Ch06.prop_bilateral_sign
#print axioms BizModelFormalism.Ch06.cor_m_ccc_comovement
#print axioms BizModelFormalism.Ch06.prop_cadmin_optimal_tau_foc
#print axioms BizModelFormalism.Ch06.prop_cadmin_optimal_tau_soc
#print axioms BizModelFormalism.Ch06.prop_G_investment_discrete
#print axioms BizModelFormalism.Ch06.prop_G_investment_marginal
#print axioms BizModelFormalism.Ch06.cor_G_bstar_complement
#print axioms BizModelFormalism.Ch06.prop_pooling_endog_deriv
#print axioms BizModelFormalism.Ch06.prop_pooling_endog_linear_opt
#print axioms BizModelFormalism.Ch06.prop_pooling_socially_excessive
#print axioms BizModelFormalism.Ch06.prop_menu_selection_bound
#print axioms BizModelFormalism.Ch06.prop_menu_load_elasticity
#print axioms BizModelFormalism.Ch06.prop_cap_time_varying

-- Chapter 7 (Section 7.1: Phase Transitions, Hysteresis, Stranded Assets & Open Boundary — 10 theorems)
#print axioms BizModelFormalism.Ch06Phase.prop_phase_transition_sign_flip
#print axioms BizModelFormalism.Ch06Phase.prop_hysteresis_entry_drop
#print axioms BizModelFormalism.Ch06Phase.prop_hysteresis_growth_boost
#print axioms BizModelFormalism.Ch06Phase.prop_stranded_asset_npv
#print axioms BizModelFormalism.Ch06Phase.prop_stranded_accel_monotonic
#print axioms BizModelFormalism.Ch06Phase.prop_open_boundary_undecidable
#print axioms BizModelFormalism.Ch06Phase.prop_coupled_margin_decay_monotonic
#print axioms BizModelFormalism.Ch06Phase.prop_coupled_stranding_horizon
#print axioms BizModelFormalism.Ch06Phase.prop_coupled_stranding_compression
#print axioms BizModelFormalism.Ch06Phase.prop_hysteresis_writedown_revival

-- Chapter 7 (Section 7.2: Multi-Agent Cash-Flow Network Dynamics — 16 theorems)
#print axioms BizModelFormalism.Ch06Network.prop_network_antisym_sum_zero
#print axioms BizModelFormalism.Ch06Network.prop_network_aggregate_W
#print axioms BizModelFormalism.Ch06Network.prop_network_contagion_default
#print axioms BizModelFormalism.Ch06Network.prop_network_domino_cascade
#print axioms BizModelFormalism.Ch06Network.prop_network_circular_conservation
#print axioms BizModelFormalism.Ch06Network.prop_network_external_funding_floor
#print axioms BizModelFormalism.Ch06Network.prop_network_row_sum_attenuation
#print axioms BizModelFormalism.Ch06Network.prop_network_clearing_fixed_bound
#print axioms BizModelFormalism.Ch06Network.prop_network_hub_collapse_amplification
#print axioms BizModelFormalism.Ch06Network.prop_network_clearing_conservation
#print axioms BizModelFormalism.Ch06Network.prop_network_concentration_breach_ratio
#print axioms BizModelFormalism.Ch06Network.prop_network_dso_stretch_breach
#print axioms BizModelFormalism.Ch06Network.prop_network_common_buyer_amplification
#print axioms BizModelFormalism.Ch06Network.prop_network_eisenberg_noe_monotone
#print axioms BizModelFormalism.Ch06Network.prop_network_eisenberg_noe_shock_monotone
#print axioms BizModelFormalism.Ch06Network.prop_network_upstream_operating_leverage

-- Chapter 6 (Section 6.8: Adverse-Selection Screening & Real-Option Φ-Switching — 8 theorems)
#print axioms BizModelFormalism.Ch06ScreeningOption.prop_screening_ic_band
#print axioms BizModelFormalism.Ch06ScreeningOption.prop_screening_band_nonempty
#print axioms BizModelFormalism.Ch06ScreeningOption.prop_screening_single_crossing
#print axioms BizModelFormalism.Ch06ScreeningOption.prop_screening_monitoring_feasible
#print axioms BizModelFormalism.Ch06ScreeningOption.prop_real_option_multiple_gt_one
#print axioms BizModelFormalism.Ch06ScreeningOption.prop_real_option_inertia_band
#print axioms BizModelFormalism.Ch06ScreeningOption.prop_real_option_uncertainty_widens
#print axioms BizModelFormalism.Ch06ScreeningOption.prop_real_option_deterministic_gap

-- Chapter 7 (Section 7.3: Cash-Flow-Anchored Market Valuation, Signal Filtering & Capital Allocation — 10 theorems)
#print axioms BizModelFormalism.Ch06Market.prop_market_dilution_wall
#print axioms BizModelFormalism.Ch06Market.prop_market_reflexive_spiral
#print axioms BizModelFormalism.Ch06Market.prop_market_buyback_floor
#print axioms BizModelFormalism.Ch06Market.prop_market_retire_horizon
#print axioms BizModelFormalism.Ch06Market.prop_market_sbc_floor_drag
#print axioms BizModelFormalism.Ch06Market.prop_market_boundary_sensitivity_explosion
#print axioms BizModelFormalism.Ch06Market.prop_market_sentiment_orthogonality
#print axioms BizModelFormalism.Ch06Market.prop_market_mos_real_option
#print axioms BizModelFormalism.Ch06Market.prop_market_kelly_optimal_growth
#print axioms BizModelFormalism.Ch06Market.prop_market_overbet_ruin_zone

-- Part II
#print axioms BizModelFormalism.Part2.prop_binding_switch
#print axioms BizModelFormalism.Part2.prop_allocation
#print axioms BizModelFormalism.Part2.prop_unmanned_period
#print axioms BizModelFormalism.Part2.prop_granularity
#print axioms BizModelFormalism.Part2.prop_simultaneity
#print axioms BizModelFormalism.Part2.prop_beneficiary
#print axioms BizModelFormalism.Part2.cor_exclusion
#print axioms BizModelFormalism.Part2.cor_growth_needs_capital

-- Chapter 12 (AI Business Use Case)
#print axioms BizModelFormalism.Ch11.prop_ai_flat_rate_general
#print axioms BizModelFormalism.Ch11.prop_ai_pareto_collapse
#print axioms BizModelFormalism.Ch11.prop_ai_credit_bucket_escape
#print axioms BizModelFormalism.Ch11.prop_ai_capex_growth_trap
#print axioms BizModelFormalism.Ch11.prop_ai_initial_capital_bound
#print axioms BizModelFormalism.Ch11.prop_ai_wrapper_ccc
#print axioms BizModelFormalism.Ch11.prop_ai_hitl_verification
#print axioms BizModelFormalism.Ch11.prop_ai_jevons_deriv
#print axioms BizModelFormalism.Ch11.prop_ai_jevons_regime_split
#print axioms BizModelFormalism.Ch11.prop_ai_dynamic_cap_invariant

-- Chapter 13: Contemporary Business Models (BNPL, Data Centers, Creator Economy)
#print axioms BizModelFormalism.Ch12.prop_bnpl_unit_margin
#print axioms BizModelFormalism.Ch12.prop_bnpl_ccc_securitization
#print axioms BizModelFormalism.Ch12.prop_dc_infra_growth_ceiling
#print axioms BizModelFormalism.Ch12.prop_dc_leverage_expansion
#print axioms BizModelFormalism.Ch12.prop_dc_ppa_variance_reduction
#print axioms BizModelFormalism.Ch12.prop_creator_zero_mc_reversal
#print axioms BizModelFormalism.Ch12.prop_creator_platform_asymmetry

-- Unified Master State-Space System, Hub Projections, Discrete Trajectories & Finite-Sum Theorems (14 theorems)
#print axioms BizModelFormalism.MasterSystem.master_balance_sheet_identity
#print axioms BizModelFormalism.MasterSystem.master_firmstate_rmax
#print axioms BizModelFormalism.MasterSystem.master_firmstate_debt_covenant
#print axioms BizModelFormalism.MasterSystem.master_firmstate_gov_floor
#print axioms BizModelFormalism.MasterSystem.master_discrete_fcf_exact
#print axioms BizModelFormalism.MasterSystem.master_maint_capex_unit_elasticity
#print axioms BizModelFormalism.MasterSystem.master_trajectory_cash_closed_form
#print axioms BizModelFormalism.MasterSystem.master_trajectory_finite_insolvency
#print axioms BizModelFormalism.MasterSystem.master_trajectory_share_closed_form
#print axioms BizModelFormalism.MasterSystem.master_trajectory_dilution_monotone
#print axioms BizModelFormalism.MasterSystem.master_trajectory_buyback_shrink
#print axioms BizModelFormalism.MasterSystem.master_finset_heavy_tail_loss
#print axioms BizModelFormalism.MasterSystem.master_finset_pooling_variance
#print axioms BizModelFormalism.MasterSystem.master_kelly_strict_concavity

-- Knaster-Tarski Fixed-Point Existence & Picard Convergence for Eisenberg-Noe Clearing (8 theorems)
#print axioms BizModelFormalism.EisenbergNoeTarski.enOp_in_box
#print axioms BizModelFormalism.EisenbergNoeTarski.enOp_monotone
#print axioms BizModelFormalism.EisenbergNoeTarski.en_pStar_mem_postFix
#print axioms BizModelFormalism.EisenbergNoeTarski.en_greatest_fixed_point_exists
#print axioms BizModelFormalism.EisenbergNoeTarski.en_pStar_is_greatest
#print axioms BizModelFormalism.EisenbergNoeTarski.en_pStar_monotone_in_cash
#print axioms BizModelFormalism.EisenbergNoeTarski.en_picard_antitone
#print axioms BizModelFormalism.EisenbergNoeTarski.en_picard_ge_pStar

-- Chapter 6 & 7 Advanced Theoretical Pillars (15 theorems)
#print axioms BizModelFormalism.Ch07Advanced.prop_jump_diffusion_ruin_exponent
#print axioms BizModelFormalism.Ch07Advanced.prop_jump_diffusion_buffer_larger
#print axioms BizModelFormalism.Ch07Advanced.prop_debt_maturity_rollover_wall
#print axioms BizModelFormalism.Ch07Advanced.prop_inflation_margin_compression
#print axioms BizModelFormalism.Ch07Advanced.prop_inflation_nwc_trap
#print axioms BizModelFormalism.Ch07Advanced.prop_heterogeneous_skimming_threshold
#print axioms BizModelFormalism.Ch07Advanced.prop_heterogeneous_two_tier_dominance
#print axioms BizModelFormalism.Ch07Advanced.prop_entry_competition_moat_dual
#print axioms BizModelFormalism.Ch07Advanced.prop_entry_competition_moat_survival
#print axioms BizModelFormalism.Ch07Advanced.prop_governance_floor_discount
#print axioms BizModelFormalism.Ch07Advanced.prop_governance_duality_us_jp
#print axioms BizModelFormalism.Ch07Advanced.prop_jump_kelly_hard_cliff
#print axioms BizModelFormalism.Ch07Advanced.prop_jump_kelly_leftward_shift
#print axioms BizModelFormalism.Ch07Advanced.prop_jump_kelly_exact_lt_quad
#print axioms BizModelFormalism.Ch07Advanced.prop_endogenous_institution_moderation
