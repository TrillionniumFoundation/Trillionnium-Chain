"""Synthetic structural PNX1 reader controls. No signed tx, dispatch or funds."""
import copy
import unittest

import dev_evaluation_payment as payment
import cell_learning_business_economics as economics
from test_cell_learning_business_economics import synthetic_fixture, wire_hash


def wire(network, sender, nonce, tag, payload):
    # Deliberately invalid all-zero signature: only reader byte relations tested.
    return (b'PNX1'+bytes.fromhex(network)+bytes.fromhex(sender)+nonce.to_bytes(8,'little')+
            (20).to_bytes(8,'little')+(1).to_bytes(8,'little')+bytes([tag])+
            len(payload).to_bytes(2,'little')+payload+bytes(64))


def fixture():
    report, expected=synthetic_fixture()
    service=expected['service']; terms=service['terms']; task=report['task']; output=report['output']
    contract=service['contract_digest']; payer=service['payer']; network=expected['context']['network']
    ns=b'dev-circuit-owned-timeval-v1'; schema='trnm-isolated-circuit-evaluation-request-v3'
    report['claim']=wire_hash(ns+b'-claim',bytes.fromhex(task))
    report['operation']=wire_hash(ns+b'-operation',bytes.fromhex(task),bytes.fromhex(terms['request']))
    report['target_scope_commitment']=terms['evaluation_protocol']
    record=report['original_full_contract']; record['resolution'].update(kind='arbitrator_paid',actor=list(bytes.fromhex(terms['arbitrator'])),evidence=list(bytes.fromhex(report['target_receipt_commitment'])))
    term_bytes=b''.join(bytes.fromhex(terms[name]) for name in economics.TERM_DIGESTS)+b''.join(terms[name].to_bytes(8,'little') for name in economics.TERM_NUMBERS)
    reserve=wire(network,payer,1,2,b'TSC1'+bytes.fromhex(task)+term_bytes)
    delivery=wire(network,terms['provider'],1,4,bytes.fromhex(task+output))
    arbitration=wire(network,terms['arbitrator'],2,5,b'TSD1'+bytes.fromhex(task+contract+output+report['target_receipt_commitment'])+b'\x01')
    report['original_delivery_operation']=wire_hash(b'tx-id',delivery)
    for key in ('historical_payment','current_payment'): report[key]['operation']=wire_hash(b'tx-id',arbitration)
    return dict(schema=schema,source_listing_sha256=terms['evaluation_protocol']),dict(terms=record['terms'],task=task,claim=report['claim'],operation=report['operation'],signed_reservation=reserve.hex(),reserved_units=terms['budget']),report,dict(signed_delivery=delivery.hex(),signed_arbitration=arbitration.hex()),output

class FreshPaymentWireControls(unittest.TestCase):
    def test_consistent_fake_wire_never_grants_authority(self):
        got=payment.payment_wire_bindings(*fixture())
        self.assertTrue(got['contract_and_task_recomputed'])
        self.assertTrue(got['signed_reservation_terms_matched'])
        for name in ('signatures_verified','native_transition_replayed','current_branch_membership_authenticated','native_payment_verified','settlement_authorized','consensus_credit_authorized'):self.assertIs(got[name],False)

    def test_changed_context_and_amount_refuse(self):
        for mutate in (lambda a,r,c,e: r.update(reserved_units=8),lambda a,r,c,e: r.update(claim='00'*32),lambda a,r,c,e: a.update(source_listing_sha256='ff'*32),lambda a,r,c,e: c.update(target_receipt_commitment='aa'*32),lambda a,r,c,e: c['current_payment'].update(gross_escrow_debit=8),lambda a,r,c,e: c['current_payment']['anchor'].update(height=10)):
            a,r,c,e,o=fixture();mutate(a,r,c,e)
            with self.assertRaises(ValueError): payment.payment_wire_bindings(a,r,c,e,o)

    def test_changed_envelope_bytes_and_tx_identity_refuse(self):
        for key,index in [('signed_delivery',4),('signed_delivery',95),('signed_arbitration',-1)]:
            a,r,c,e,o=fixture();raw=bytearray.fromhex(e[key]);raw[index]^=1;e[key]=raw.hex()
            with self.assertRaises(ValueError):payment.payment_wire_bindings(a,r,c,e,o)

if __name__=='__main__':unittest.main(verbosity=2)
