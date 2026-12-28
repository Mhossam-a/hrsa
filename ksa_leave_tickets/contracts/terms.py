"""The additional terms companies usually ask for. They go to KSA HR Settings with one button, where HR
and their lawyer change them; nothing prints them from here.

They stay inside the Labor Law: Article 83 wants the confidentiality and the non-competition in writing,
with a time (two years at most for the competition), a place and a type of work, and Article 58 wants a
written consent before a transfer that changes the home of the employee."""

import frappe

SETTINGS = "KSA HR Settings"

USUAL = (
	{
		"title": "السرية",
		"title_en": "Confidentiality",
		"for_new": 1,
		"text": "يلتزم الطرف الثاني بالمحافظة على سرية المعلومات الفنية والتجارية والمالية وبيانات العملاء والعاملين التي يطلع عليها بسبب عمله، وبألا يفشيها ولا يستعملها لغير أغراض العمل، طوال مدة هذا العقد ولمدة سنتين من تاريخ انتهائه، داخل المملكة العربية السعودية، وفي حدود نشاط الطرف الأول ونوع العمل الذي كان يؤديه.",
		"text_en": "The Second Party shall keep confidential the technical, commercial and financial information and the data of customers and employees that they learn because of their work, and shall not disclose it or use it for anything other than the work, throughout this contract and for two years after it ends, within the Kingdom of Saudi Arabia, and within the activity of the First Party and the type of work the Second Party performed.",
	},
	{
		"title": "الملكية الفكرية",
		"title_en": "Intellectual Property",
		"for_new": 1,
		"text": "تؤول إلى الطرف الأول حقوق المصنفات والبرامج والتصاميم والتقارير وقواعد البيانات والاختراعات التي يعدها الطرف الثاني أثناء عمله لدى الطرف الأول وبسببه، وذلك وفقاً للأنظمة المعمول بها في المملكة العربية السعودية.",
		"text_en": "The rights in the works, software, designs, reports, databases and inventions that the Second Party makes during and because of their work for the First Party belong to the First Party, in accordance with the laws in force in the Kingdom of Saudi Arabia.",
	},
	{
		"title": "العهدة",
		"title_en": "Company Property",
		"for_new": 1,
		"text": "يحافظ الطرف الثاني على ما يتسلمه من الطرف الأول من أجهزة ومعدات ومركبات وبطاقات ومستندات، ويعيدها عند طلبها أو عند انتهاء هذا العقد بالحالة التي تسلمها عليها، مع مراعاة الاستهلاك الناتج عن الاستعمال المعتاد.",
		"text_en": "The Second Party shall take care of the devices, equipment, vehicles, cards and documents received from the First Party, and return them on request or when this contract ends, in the condition in which they were received, except for normal wear.",
	},
	{
		"title": "مكان العمل",
		"title_en": "Place of Work",
		"for_new": 0,
		"text": "يجوز للطرف الأول تكليف الطرف الثاني بالعمل في أي من فروعه أو مواقع عملائه داخل المدينة المحددة في البند رقم (4). ولا ينقل الطرف الثاني إلى مكان آخر يقتضي تغيير محل إقامته إلا بموافقته كتابة، وفقاً للمادة (58) من نظام العمل.",
		"text_en": "The First Party may assign the Second Party to any of its branches or its customers' sites inside the city named in Clause No. (4). The Second Party is not transferred to another place that requires a change of residence without their written consent, in accordance with Article (58) of the Labor Law.",
	},
	{
		"title": "عدم المنافسة",
		"title_en": "Non-Competition",
		"for_new": 0,
		"text": "حيث إن عمل الطرف الثاني يسمح له بمعرفة عملاء الطرف الأول، يلتزم الطرف الثاني بألا ينافسه بعد انتهاء هذا العقد لمدة سنة واحدة من تاريخ انتهاء العلاقة بين الطرفين، في المدينة المحددة في البند رقم (4)، وفي نوع العمل الذي كان يؤديه لدى الطرف الأول، سواء بالعمل لدى منافس له أو لحسابه الخاص، وفقاً للمادة (83) من نظام العمل.",
		"text_en": "Since the work of the Second Party allows them to know the customers of the First Party, the Second Party shall not compete with the First Party after this contract ends, for one year from the end of the relationship between the Parties, in the city named in Clause No. (4), and in the type of work they performed for the First Party, whether by working for a competitor or for themselves, in accordance with Article (83) of the Labor Law.",
	},
)


@frappe.whitelist()
def usual():
	frappe.has_permission(SETTINGS, "write", throw=True)
	return USUAL
