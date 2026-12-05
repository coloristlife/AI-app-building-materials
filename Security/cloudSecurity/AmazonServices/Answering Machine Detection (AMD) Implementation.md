To implement this control effectively and ensure that confidential data is not exposed to a voicemail recording, you must coordinate your backend API call with the routing logic inside your Amazon Connect Contact Flow. 

Here is the step-by-step implementation guide, followed by the official AWS sources of truth.

### Step 1: Configure the Backend API Call
When your backend system triggers the outbound call via the `StartOutboundVoiceContact` API, you need to pass the **`AnswerMachineDetectionConfig`** parameter. 

Your JSON payload (or SDK equivalent) must enable Answering Machine Detection (AMD). Note that when you enable this feature, AWS requires you to set the `TrafficType` parameter to `CAMPAIGN`.

**Example JSON Payload:**
```json
{
  "DestinationPhoneNumber": "+1234567890",
  "InstanceId": "your-instance-id",
  "ContactFlowId": "your-outbound-contact-flow-id",
  "TrafficType": "CAMPAIGN",
  "AnswerMachineDetectionConfig": {
    "EnableAnswerMachineDetection": true,
    "AwaitAnswerMachinePrompt": false 
  }
}
```
*Note: Setting `AwaitAnswerMachinePrompt` to `false` is recommended here since your goal is to disconnect immediately upon detecting a machine, rather than waiting for the voicemail beep.*

### Step 2: Configure the Amazon Connect Contact Flow
The `ContactFlowId` you pass in the API call should point to an **Outbound Contact Flow**. Inside this flow, Amazon Connect will use its built-in ML models to determine who (or what) answered the call.

1. **Add the "Check call progress" block:**
   Drag and drop the **Check call progress** block onto your flow canvas. This block automatically ingests the AMD analysis from your API call and provides distinct routing branches.
2. **Route the "Answering machine" branch to Disconnect:**
   To enforce your data privacy control, drag a **Disconnect / hang up** block onto the canvas. Connect the **Answering machine** branch of the *Check call progress* block directly to this disconnect block. This guarantees the call drops instantly without reading confidential info.
3. **Route the "Call answered" (Human) branch:**
   Connect the **Call answered** branch to your standard contact center logic (e.g., a *Play prompt* block to read the confidential data, or an *Authenticate customer* block).
4. **Handle Fallbacks:**
   Connect the **Error** and **Not detected** branches to either a safe fallback prompt (e.g., "Please call us back") or a disconnect block to fail securely.

---

### Sources of Truth (AWS Official Documentation)

1. **API Implementation (`StartOutboundVoiceContact`):**
   The AWS API Reference details the `AnswerMachineDetectionConfig` data type, including the requirement that `TrafficType` must be set to `CAMPAIGN` when `EnableAnswerMachineDetection` is true. [1]
   *Source:* [AWS API Reference: StartOutboundVoiceContact](https://docs.aws.amazon.com/connect/latest/APIReference/API_StartOutboundVoiceContact.html)
   
2. **Contact Flow Implementation (`Check call progress` block):**
   The Amazon Connect Administrator Guide explains that the *Check call progress* block "engages with the output provided by an answering machine, and provides branches to route the contact accordingly" (such as Human, Answering machine, and Error). [2]
   *Source:* [AWS Admin Guide: Check call progress flow block](https://docs.aws.amazon.com/connect/latest/adminguide/check-call-progress.html)

3. **Best Practices for AMD in Amazon Connect:**
   AWS explicitly documents the practice of routing the *Answering Machine* branch to specific experiences (like dropping the call or leaving a generic message) to protect the outbound campaign's integrity. [3]
   *Source:* [AWS Admin Guide: Best practices for Amazon Connect outbound campaigns](https://docs.aws.amazon.com/connect/latest/adminguide/best-practices-amd.html)