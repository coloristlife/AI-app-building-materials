Here is the step-by-step guide to implementing this workflow, including the backend code, Amazon Connect flow configuration, and the official AWS sources of truth. 

### Step 1: Backend Implementation (`StartOutboundVoiceContact`)
When you trigger the outbound call from your backend system, you must pass the custom data using the `Attributes` parameter. Amazon Connect stores these as **User-Defined attributes** for the duration of the contact. 

Here is an example using Python (Boto3):

```python
import boto3

client = boto3.client('connect')

response = client.start_outbound_voice_contact(
    DestinationPhoneNumber='+1234567890',
    ContactFlowId='your-contact-flow-id',
    InstanceId='your-instance-id',
    SourcePhoneNumber='+1987654321', # Your Amazon Connect claimed number
    Attributes={
        'SecurityCode': '8975'
    }
)
```

### Step 2: Amazon Connect Flow Configuration (`Play prompt`)
Once the API executes, Amazon Connect initiates the specified Outbound Contact Flow. To read this attribute back to the user, you must use JSONPath syntax in a **Play prompt** block. 

1. Open your Amazon Connect instance and navigate to your Contact Flow.
2. Drag a **Play prompt** block onto the canvas.
3. Select **Text-to-speech or chat text** (TTS).
4. Enter the text referencing the attribute via JSONPath: 
   `The system verification code is $.Attributes.SecurityCode`
5. Connect the block to your flow logic and **Publish** the flow.

*(Best Practice Tip: By default, TTS might read "8975" as "eight-thousand nine-hundred seventy-five". To force Amazon Connect to read it as individual digits ("eight, nine, seven, five"), use SSML instead of plain text in the Play prompt block)*:
```xml
<speak>
  The system verification code is <say-as interpret-as="digits">$.Attributes.SecurityCode</say-as>
</speak>
```

---

### Sources of Truth (AWS Documentation)

1. **StartOutboundVoiceContact API & Attributes:**
   The AWS SDK/API documentation defines the `Attributes` map parameter as the correct method to pass custom key-value pairs (like `SecurityCode`: `8975`) into a newly initiated outbound contact.
   * **Link:** [AWS API Reference: StartOutboundVoiceContact](https://docs.aws.amazon.com/connect/latest/APIReference/API_StartOutboundVoiceContact.html)

2. **Referencing User-Defined Attributes (JSONPath):**
   The Amazon Connect Administrator Guide dictates that custom attributes passed via API or Lambda are accessed using the `$.Attributes.AttributeName` JSONPath syntax. 
   * **Link:** [AWS Admin Guide: How to reference contact attributes](https://docs.aws.amazon.com/connect/latest/adminguide/reference-attributes.html)

3. **Play Prompt Block & Text-to-Speech:**
   The Administrator Guide outlines how to configure the **Play prompt** block to dynamically read variables using Text-to-Speech (TTS) and how to apply SSML if you need granular control over the pronunciation of digits.
   * **Link:** [AWS Admin Guide: Play prompt flow block](https://docs.aws.amazon.com/connect/latest/adminguide/play-prompt.html)

# What is SSML
**SSML** stands for **Speech Synthesis Markup Language**. 

It is an XML-based language used to tell a Text-to-Speech (TTS) engine—like Amazon Polly, which powers Amazon Connect—*exactly* how to read out text. 

By default, TTS engines guess how to read numbers, dates, or abbreviations based on standard language rules. SSML allows you to override those guesses and control the pitch, pronunciation, speed, volume, and pauses of the computer-generated voice.

### Why do you need SSML in Amazon Connect?
Without SSML, if you pass the number `"8975"` to a **Play prompt** block, the system will likely read it as *"Eight-thousand nine-hundred seventy-five."* 

By wrapping the text in SSML tags, you can force the system to read it as individual digits: *"Eight, nine, seven, five."*

### Common Examples of SSML

To use SSML in an Amazon Connect **Play prompt** block, you must set the format to SSML and wrap your entire text in `<speak>` and `</speak>` tags.

**1. Reading numbers as individual digits (Great for Security Codes or PINs):**
```xml
<speak>
    Your verification code is <say-as interpret-as="digits">$.Attributes.SecurityCode</say-as>
</speak>
```

**2. Adding a pause (break) so the customer has time to grab a pen:**
```xml
<speak>
    Please write down your code. <break time="2s"/> 
    Ready? The code is <say-as interpret-as="digits">$.Attributes.SecurityCode</say-as>
</speak>
```

**3. Slowing down the speech rate so it's easier to hear:**
```xml
<speak>
    Your code is <prosody rate="slow"><say-as interpret-as="digits">$.Attributes.SecurityCode</say-as></prosody>
</speak>
```

**4. Spelling out acronyms:**
```xml
<speak>
    Welcome to <say-as interpret-as="spell-out">AWS</say-as> 
</speak>
```
*(This forces the bot to say "A - W - S" instead of trying to pronounce it as a single word like "aws").*

### Source of Truth (AWS Documentation)
Amazon Connect uses Amazon Polly for its text-to-speech capabilities. You can find the full list of supported SSML tags and how to use them in the AWS documentation here:

* **Amazon Connect Admin Guide:** [Use SSML to customize prompts](https://docs.aws.amazon.com/connect/latest/adminguide/ssml.html)
* **Amazon Polly Developer Guide:** [Supported SSML Tags](https://docs.aws.amazon.com/polly/latest/dg/supportedtags.html)