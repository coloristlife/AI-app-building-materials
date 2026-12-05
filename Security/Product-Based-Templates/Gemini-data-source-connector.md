

# Connector and data store concepts

https://docs.cloud.google.com/gemini/enterprise/docs/connectors/introduction-to-connectors-and-data-stores

To put it simply: A **Data Store Connector** is the overarching tool that connects Gemini to a third-party source (like GitHub, Jira, or Salesforce). **Federated Search** (or a Federated Connector) is a *specific method* that the connector uses to retrieve the data. **Data ingestion (indexing)** copies data into the Gemini Enterprise index.

Here is how Google Cloud distinguishes them:

### 1. Data Store / Data Store Connector
A "Data Store" is the logical container you create in Google Cloud to represent external data. A "Connector" is the integration that links this Data Store to the third-party platform (e.g., the GitHub Connector).

When you configure a data store connector, you can retrieve data in one of two ways, depending on what the connector supports: **Data Ingestion** or **Data Federation**.

### 2. Data Ingestion (Indexing)
If a connector uses data ingestion, it acts like a traditional search engine crawler. It **syncs, copies, and indexes** the data from the third-party system and stores it directly inside Google Cloud.
*   **Pros:** Faster search speeds, higher search quality, and the data stays within your Google Cloud boundary once ingested.
*   **Cons:** Consumes Google Cloud storage space and takes time to sync.

### 3. Federated Search (Federated Connectors)
If a connector uses federated search, it **does not copy or store the data in Google Cloud**. Instead, when a user asks Gemini a question, the federated connector translates that query and sends it *live (on the fly)* directly to the third-party system's API (e.g., GitHub's API). The third-party system processes the search and sends the results back to Gemini to generate an answer.
*   **Pros:** No data storage costs in GCP, and you always get real-time, up-to-the-second data.
*   **Cons:** Because the query is executed live, your prompt/query string is sent outside of Google Cloud to the third-party system. 

### Why this matters for the GitHub Connector Security:
The Gemini Enterprise **GitHub connector acts as a Federated Connector**. 

This is why the security warnings in your previous prompt heavily emphasize **Data Leakage**. Because it uses *federated search*, anytime a developer asks Gemini a question about their code, that specific query string (which might accidentally contain sensitive context or conversation history) is dispatched directly to GitHub's servers to fetch the results. Once it leaves Google Cloud, it becomes subject to GitHub's privacy policies and terms of service, bypassing GCP's internal data boundaries.


----
# Authentication and Authorization

**Employee authentication and authorization are the most critical parts of this entire process.** 

If the system only authenticated the *application* (Gemini) without authenticating the *employee* asking the question, it would create a massive security flaw known as the **"Confused Deputy Problem."** In that scenario, any employee could ask Gemini to read the CEO’s email, and because Gemini has access to Microsoft Graph, it would comply.

Here is exactly how the employee's authentication and authorization fit into the workflow:

### 1. Employee Authentication (Who are you?)
Before the employee even types the prompt, they must be securely logged into the Gemini Enterprise interface using their corporate identity (usually via Google Workspace/Cloud Identity, which is often tied to Microsoft Entra ID via Single Sign-On). 
* Because they are logged in, Gemini implicitly attaches a **User ID token** to their request. It knows exactly who is asking the question.

### 2. Employee Authorization (What are you allowed to see?)
How the employee's authorization is handled depends on the "Connector Mode" the IT team selected during setup:

**Scenario A: "Federated Search" (Real-time querying)**
If the connector is set to search Microsoft live, it uses something called **Delegated Permissions** (Identity Chaining). 
* When the Gemini connector knocks on Microsoft Graph’s door, it doesn't just say, *"I am Gemini, give me the calendar."* 
* It says, *"I am Gemini, and I am acting on behalf of employee John.Doe@company.com. Here is the cryptographic proof of his identity."* 
* **Microsoft Entra ID** then evaluates *both*: Is Gemini allowed to connect? AND is John Doe authorized to see this specific calendar? If John tries to ask for the CEO's calendar, Microsoft Graph denies the request because John's permissions do not allow it.
Because it is a **Data Federation** connector, no code is stored in Google Cloud. Instead, every time a developer asks Gemini a question about their code, Gemini dynamically translates that question into an API call and shoots it over the public internet directly to GitHub's servers to get the answer in real time

**Scenario B: "Data Ingestion" (Vector Database querying)**
If the connector is set to constantly sync emails into a Google Cloud Data Store in the background, it uses **Application Permissions**.
* In this mode, the Gemini connector syncs *everyone's* emails into the database. 
* To protect the data, Google Cloud applies **Document-Level Security (ACLs - Access Control Lists)** to the data store. 
* When John asks, *"What time is my meeting?"*, Gemini checks John's authenticated Google ID against the ACLs in the vector database. It filters the search so John can *only* retrieve vectors that originated from his own Microsoft inbox.

 If this were a **Data Ingestion** connector, Gemini would pull a copy of all your GitHub repositories, index them, and store them securely inside your Google Cloud project. When you asked a question, it would search that internal Google Cloud database.

### Summary
Without the employee's authentication, the AI doesn't know whose data to retrieve. Without the employee's authorization being passed along (either to Microsoft Graph or to the Google Data Store's security filters), the system would violate "Least Privilege" and expose the entire company's communications to anyone using the chat interface.



# Connection Modes

The Trade-off:
While Data Ingestion is better for query privacy (and usually provides faster, higher-quality search results), it requires copying your massive Microsoft data repositories into Google Cloud storage, which introduces storage costs and means your data now resides in two different cloud providers. Federated Search is cheaper and easier to set up because the data stays exclusively in Microsoft, but it comes at the cost of sending your live search queries over to Microsoft's APIs.

https://medium.com/@mthammus/gemini-enterprise-microsoft-365-the-secure-broker-model-for-onedrive-outlook-and-sharepoint-7ad87a351b26




