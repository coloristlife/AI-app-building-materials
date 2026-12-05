To maintain compliance (such as PCI-DSS for credit cards, or HIPAA/PII standards for Social Security Numbers and PINs), you must ensure that sensitive customer inputs are never written in plain text to your AWS CloudWatch logs. 

When Contact Flow Logs are enabled, Amazon Connect logs every step of the contact flow, including the exact digits a customer presses on their keypad (DTMF). 

Here is the step-by-step guide on how to implement the "Set logging behavior" toggle to protect this data, along with the visual flow order and official AWS sources of truth.

### Step-by-Step Implementation

#### 1. Disable Logging *Before* the Input
You must turn off the "recording" of logs just before the system asks the customer for their sensitive information.
1. Open your Amazon Connect Contact Flow.
2. Search for the **Set logging behavior** block in the left navigation pane and drag it onto the canvas.
3. Connect your flow to this block right before you intend to ask for the data.
4. Click on the block to open its properties.
5. Under *Logging behavior*, select **Disable**.
6. Click **Save**.

#### 2. Collect the Sensitive Data
Now that logging is paused, it is safe to collect the data.
1. Drag a **Store customer input** block onto the canvas.
2. Connect the **Success** branch of the *Set logging behavior (Disable)* block to this input block.
3. Configure the input block to ask the customer for their data (e.g., *"Please enter your 4-digit PIN"*). Set the input type to DTMF (keypad) or Voice. 
*Because logging is disabled, the digits the customer types will NOT be printed to CloudWatch.*

#### 3. Process the Data (Securely)
You usually need to validate this data against your backend.
1. Drag an **Invoke AWS Lambda function** block onto the canvas.
2. Connect the **Success** branch of the *Store customer input* block to the Lambda block.
3. Configure the Lambda block to securely pass the input to your database. You reference the secure input using the system variable: `$.StoredCustomerInput` or `$.Lex.SessionAttributes` (depending on your bot setup).

#### 4. Re-Enable Logging
Once the sensitive data is processed and is no longer being actively handled by the flow blocks, you must turn logging back on so you can troubleshoot the rest of the call.
1. Drag a second **Set logging behavior** block onto the canvas.
2. Connect the **Success** (and optionally the **Error**) branches of your Lambda block to this new block.
3. Click on the block to open its properties.
4. Under *Logging behavior*, select **Enable**.
5. Click **Save**.
6. Route the **Success** branch of this block to the rest of your normal call flow.

---

### Visualizing the Flow Order
Your flow canvas should look exactly like this sequence:

`... [Previous Call Logic]` **➜** `[Set logging behavior: DISABLE]` **➜** `[Store customer input]` **➜** `[Invoke AWS Lambda function]` **➜** `[Set logging behavior: ENABLE]` **➜** `[Continue Call] ...`

---

### Additional Security Warning
Toggling the **Set logging behavior** block only stops logs from going to **CloudWatch**. If you use a **Set contact attributes** block to save the customer's PIN as a User-Defined Attribute, that PIN will still be visible in plain text inside the **Contact Trace Record (CTR)** in the Amazon Connect dashboard. 

**Best Practice:** Do not save sensitive inputs as contact attributes. Pass them directly from the *Store customer input* block into your Lambda function, and have your Lambda function return a non-sensitive token or a simple "Success/Fail" boolean attribute to guide the rest of the flow.

---

### Sources of Truth (AWS Documentation)

1. **Set Logging Behavior Block:**
   The AWS Administrator Guide explicitly outlines the use case of toggling this block to prevent sensitive data, such as passwords or credit card numbers, from being written to CloudWatch logs.
   * **Link:** [AWS Admin Guide: Set logging behavior flow block](https://docs.aws.amazon.com/connect/latest/adminguide/set-logging-behavior.html)

2. **Best Practices for Handling Sensitive Data:**
   AWS documentation warns administrators to disable logging around `Store customer input` blocks and advises against saving sensitive data as Contact Attributes to keep CTRs clean.
   * **Link:** [AWS Admin Guide: Best practices for handling sensitive data in Amazon Connect](https://docs.aws.amazon.com/connect/latest/adminguide/contact-flow-best-practices.html#best-practices-sensitive-data)