import { useNavigate } from "react-router-dom";
import { useState } from "react";
import { Heart, Stethoscope, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";

const LoginPage = () => {
  const navigate = useNavigate();
  const [selectedHospital, setSelectedHospital] = useState<string | null>(null);
  const [selectedDistrict, setSelectedDistrict] = useState<string | null>(null);

  const districts = {
    Chennai: [
      "Apollo Hospital Greams Road",
      "SIMS Hospitals",
      "Apollo Spectra Hospital",
      "Rela Hospital",
      "MIOT International",
    ],
    Thiruvallur: [
      "Sunshine Multispeciality Hospital",
      "MV Life Care Multispeciality Hospital",
      "Grand Care Multispeciality Hospital",
      "Logidasan Hospital",
      "G.K. Hospitals",
    ],
    Kanchipuram: [
      "Sri Dkk Multispeciality Hospital",
      "Sri Ne Medical Foundation",
      "EMMESS Women Care Centre",
      "Sankara Multi Speciality Hospital",
      "Krupa Hospital",
    ],
    Chengalpattu: [
      "Medway JSP Hospital",
      "Sree Renga Hospital",
      "SIVA Hospital 24x7",
      "Sai Fertility Centre and Hospital",
      "Athveka Multispeciality Clinic",
    ],
    Viluppuram: [
      "E.S. Hospital",
      "Medway Hospitals",
      "Dr Agarwals Eye Hospital",
      "Sundara Pandian Bone and Joint Hospital",
      "Jayam Nallam Hospital",
    ],
  };

  return (
    <div className="flex min-h-screen bg-background">
      <div className="w-64 border-r bg-card p-4 overflow-y-auto animate-in slide-in-from-left-2 fade-in duration-500">
        <style>{`
          @keyframes slideInFade {
            from {
              opacity: 0;
              transform: translateX(-10px);
            }
            to {
              opacity: 1;
              transform: translateX(0);
            }
          }
          .sidebar-enter {
            animation: slideInFade 400ms ease;
          }
          .accordion-content-animate {
            transition: max-height 300ms ease, opacity 300ms ease;
          }
        `}</style>
        <Accordion type="single" collapsible className="w-full sidebar-enter">
          {Object.entries(districts).map(([district, hospitals]) => (
            <AccordionItem key={district} value={district} className="border-b border-border/40">
              <AccordionTrigger className="hover:bg-primary/5 hover:pl-3 transition-all duration-200 rounded-md px-2 text-primary font-semibold">
                {district}
              </AccordionTrigger>
              <AccordionContent className="accordion-content-animate">
                <div className="space-y-1 mt-1">
                  {hospitals.map((hospital) => (
                    <button
                      key={hospital}
                      onClick={() => {
                        setSelectedHospital(hospital);
                        setSelectedDistrict(district);
                      }}
                      className={`w-full text-left px-3 py-2 text-sm rounded-md transition-all duration-200 border-l-2 ${
                        selectedHospital === hospital
                          ? "bg-primary/10 border-l-primary font-semibold text-primary"
                          : "border-l-transparent hover:bg-accent hover:border-l-primary/50"
                      }`}
                    >
                      {hospital}
                    </button>
                  ))}
                </div>
              </AccordionContent>
            </AccordionItem>
          ))}
        </Accordion>
      </div>
      <div className="flex-1 flex items-center justify-center p-4">
        <div className="w-full max-w-lg space-y-8">
          <div className="text-center space-y-2">
            <div className="inline-flex items-center justify-center gap-2 mb-2">
              <Heart className="h-10 w-10 text-primary" />
            </div>
            {selectedHospital ? (
              <>
                <h1 className="text-3xl font-bold tracking-tight text-foreground">{selectedHospital}</h1>
                <p className="text-muted-foreground">{selectedDistrict} District</p>
              </>
            ) : (
              <>
                <h1 className="text-3xl font-bold tracking-tight text-foreground">CareFlow AI</h1>
                <p className="text-muted-foreground">AI-Powered Patient Triage &amp; Hospital Operations</p>
              </>
            )}
          </div>

        <div className="grid gap-4">
          <Card
            className="cursor-pointer border-2 border-transparent transition-all hover:border-primary hover:shadow-lg"
            onClick={() => {
              if (selectedHospital && selectedDistrict) {
                localStorage.setItem('selectedHospital', selectedHospital);
                localStorage.setItem('selectedDistrict', selectedDistrict);
              } else {
                localStorage.removeItem('selectedHospital');
                localStorage.removeItem('selectedDistrict');
              }
              navigate("/triage/dashboard");
            }}
          >
            <CardHeader className="flex-row items-center gap-4 space-y-0">
              <div className="rounded-lg bg-primary/10 p-3">
                <Stethoscope className="h-6 w-6 text-primary" />
              </div>
              <div>
                <CardTitle className="text-lg">Triage Staff</CardTitle>
                <CardDescription>Upload patient data, view real-time arrivals, and run AI analysis</CardDescription>
              </div>
            </CardHeader>
            <CardContent>
              <Button className="w-full">Login as Triage Staff</Button>
            </CardContent>
          </Card>

          <Card
            className="cursor-pointer border-2 border-transparent transition-all hover:border-secondary hover:shadow-lg"
            onClick={() => {
              if (selectedHospital && selectedDistrict) {
                localStorage.setItem('selectedHospital', selectedHospital);
                localStorage.setItem('selectedDistrict', selectedDistrict);
              } else {
                localStorage.removeItem('selectedHospital');
                localStorage.removeItem('selectedDistrict');
              }
              navigate("/admin/dashboard");
            }}
          >
            <CardHeader className="flex-row items-center gap-4 space-y-0">
              <div className="rounded-lg bg-secondary/10 p-3">
                <ShieldCheck className="h-6 w-6 text-secondary" />
              </div>
              <div>
                <CardTitle className="text-lg">Hospital Admin</CardTitle>
                <CardDescription>Monitor departments, trends, risk alerts, and hospital overview</CardDescription>
              </div>
            </CardHeader>
            <CardContent>
              <Button variant="secondary" className="w-full">Login as Hospital Admin</Button>
            </CardContent>
          </Card>
        </div>

          <p className="text-center text-xs text-muted-foreground">Simulated login — no authentication required</p>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
