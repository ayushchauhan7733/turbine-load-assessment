# Turbine load assessment

Checks whether a wind turbine's loads at a site stay within the loads it was designed for.

![Site loads as a share of design loads, and site turbulence](docs/example.png)

In the example, every extreme load passes with room to spare. Two blade fatigue loads don't:

| Component | Share of design load | Fatigue life |
|---|---|---|
| Blade root flapwise | 102% | 17 years |
| Blade root edgewise | 104% | 13 years |

Going **4% over** the design load costs about a third of the 20-year life, because fatigue damage in composites rises with the tenth power of the load. A small overshoot isn't a small problem.

## Run it

```
pip install -r requirements.txt
python load_assessment.py examples --mean-speed 7.6 --shape 1.9 --turbine-class C --chart chart.png --out results.csv
```

## How it works

- **Extreme loads:** each load is multiplied by its safety factor, and the worst case for each component is compared with the design value.
- **Fatigue loads:** the load at each wind speed is weighted by how often that wind blows, using the slope of the material's fatigue curve.
- **Turbulence:** compared with the normal turbulence model in IEC 61400-1.

## Limits

- It compares loads that a simulation tool has already produced. It doesn't simulate the turbine.
- Starts, stops, parked time and wake turbulence aren't added to the fatigue loads.
- The life figure is a simple scaling for comparing options. It isn't an approved lifetime.

Run the tests with `python -m pytest`.

## About this project

A personal project by [Ayush Chauhan](https://github.com/ayushchauhan7733), an engineering team lead, built with the help of AI tools. It contains nothing from any employer, and the example data is invented. Free to reuse under the [MIT License](LICENSE).
