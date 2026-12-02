import { Modal, Steps } from 'antd'
import { useState } from 'react'

import type { CreationResponse, MediaPlan } from '../../api/types'
import type { CreateCampaignsModalProps, PlanInputValues } from '../types'
import CreationResult from './CreationResult'
import PlanInputForm from './PlanInputForm'
import PlanPreviewForm from './PlanPreviewForm'

/** "+ Create Campaigns": inputs -> editable plan preview -> result per platform. */
export default function CreateCampaignsModal({ open, onClose }: CreateCampaignsModalProps) {
  const [inputs, setInputs] = useState<PlanInputValues>()
  const [plan, setPlan] = useState<MediaPlan>()
  const [result, setResult] = useState<CreationResponse>()
  const step = result ? 2 : plan ? 1 : 0

  function reset() {
    setInputs(undefined)
    setPlan(undefined)
    setResult(undefined)
  }

  return (
    <Modal
      title="Create Campaigns"
      open={open}
      onCancel={onClose}
      afterClose={reset}
      footer={null}
      width={820}
      mask={{ closable: false }} // a click outside doesn't lose the inputs
      destroyOnHidden
    >
      <Steps
        current={step}
        size="small"
        style={{ margin: '8px 0 24px' }}
        items={[{ title: 'Inputs' }, { title: 'Preview' }, { title: 'Result' }]}
      />
      {step === 0 && (
        <PlanInputForm
          initialValues={inputs}
          onGenerated={(generated, values) => {
            setInputs(values)
            setPlan(generated)
          }}
        />
      )}
      {step === 1 && plan && (
        <PlanPreviewForm plan={plan} onBack={() => setPlan(undefined)} onCreated={setResult} />
      )}
      {step === 2 && result && <CreationResult result={result} onClose={onClose} />}
    </Modal>
  )
}
